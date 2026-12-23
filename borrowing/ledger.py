# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

"""What a borrowing owes, and the Journal Entries that record it.

Every balance is worked out again from the submitted receipts, accruals and repayments, so
cancelling one of them can never leave a stored total behind.
"""

import frappe
from frappe import _
from frappe.utils import add_days, flt, get_last_day, getdate, today

from borrowing.interest import interest_between, project_interest


def get_precision(company: str) -> int:
	currency = frappe.get_cached_value("Company", company, "default_currency")
	return frappe.get_precision("Borrowing Agreement", "principal_amount", currency=currency) or 2


def lock_agreement(agreement: str):
	"""Load the agreement and make other postings to it wait for this transaction."""
	return frappe.get_doc("Borrowing Agreement", agreement, for_update=True)


def get_repayments(agreement: str) -> list:
	return frappe.get_all(
		"Borrowing Repayment",
		filters={"borrowing_agreement": agreement, "docstatus": 1},
		fields=["name", "posting_date", "principal_paid", "interest_paid"],
		order_by="posting_date asc, creation asc",
	)


def get_accruals(agreement: str) -> list:
	return frappe.get_all(
		"Borrowing Interest Accrual",
		filters={"borrowing_agreement": agreement, "docstatus": 1},
		fields=["name", "to_date", "interest_amount"],
		order_by="to_date asc, creation asc",
	)


def get_position(agreement) -> frappe._dict:
	"""The state of `agreement`, from its submitted transactions."""
	precision = get_precision(agreement.company)
	receipt = frappe.db.get_value(
		"Borrowing Receipt",
		{"borrowing_agreement": agreement.name, "docstatus": 1},
		["name", "posting_date", "principal_amount"],
		as_dict=True,
	)
	repayments = get_repayments(agreement.name)
	accruals = get_accruals(agreement.name)
	principal = flt(receipt.principal_amount) if receipt else 0
	principal_paid = flt(sum(flt(r.principal_paid) for r in repayments), precision)
	interest_paid = flt(sum(flt(r.interest_paid) for r in repayments), precision)
	interest_accrued = flt(sum(flt(a.interest_amount) for a in accruals), precision)
	received_date = getdate(receipt.posting_date) if receipt else None
	last_accrual_date = getdate(accruals[-1].to_date) if accruals else received_date
	last_entry_date = last_accrual_date
	if repayments:
		last_entry_date = max(last_accrual_date, getdate(repayments[-1].posting_date))

	return frappe._dict(
		precision=precision,
		receipt=receipt.name if receipt else None,
		received_date=received_date,
		repayments=repayments,
		balance_changes=[
			(received_date, principal),
			*((r.posting_date, -flt(r.principal_paid)) for r in repayments),
		]
		if receipt
		else [],
		last_accrual_date=last_accrual_date,
		last_entry_date=last_entry_date,
		principal_paid=principal_paid,
		principal_outstanding=flt(principal - principal_paid, precision),
		interest_accrued=interest_accrued,
		interest_paid=interest_paid,
		interest_outstanding=flt(interest_accrued - interest_paid, precision),
	)


def interest_to_accrue(agreement, position, to_date) -> float:
	if not position.receipt or getdate(to_date) <= position.last_accrual_date:
		return 0
	return interest_between(
		position.balance_changes,
		position.last_accrual_date,
		to_date,
		agreement.interest_rate,
		agreement.day_count_basis,
		position.precision,
	)


def accrue_interest_until(agreement, to_date) -> list[str]:
	"""Post interest up to `to_date`, one accrual per calendar month so each lands in its period."""
	created = []
	to_date = getdate(to_date)
	position = get_position(agreement)
	if not position.receipt:
		return created

	current = position.last_accrual_date
	while current < to_date:
		month_end = getdate(get_last_day(add_days(current, 1)))
		current = min(month_end, to_date)
		if not interest_to_accrue(agreement, get_position(agreement), current):
			continue
		accrual = frappe.new_doc("Borrowing Interest Accrual")
		accrual.borrowing_agreement = agreement.name
		accrual.to_date = current
		accrual.flags.ignore_permissions = True
		accrual.insert()
		accrual.submit()
		created.append(accrual.name)
	return created


def update_agreement(agreement_name: str) -> None:
	"""Store the current balances, schedule and status on the agreement."""
	agreement = lock_agreement(agreement_name)
	position = get_position(agreement)
	precision = position.precision
	rows = agreement.repayment_schedule

	if position.receipt:
		interest = project_interest(
			[{"due_date": r.due_date, "principal_amount": r.principal_amount} for r in rows],
			position.received_date,
			[(r.posting_date, r.principal_paid) for r in position.repayments],
			position.last_entry_date,
			agreement.interest_rate,
			agreement.day_count_basis,
			precision,
		)
		for row, amount in zip(rows, interest, strict=True):
			row.interest_amount = amount

	principal_left, interest_left = position.principal_paid, position.interest_paid
	overdue = False
	for row in rows:
		row.principal_paid = min(flt(row.principal_amount), principal_left)
		row.interest_paid = min(flt(row.interest_amount), interest_left)
		principal_left = flt(principal_left - row.principal_paid, precision)
		interest_left = flt(interest_left - row.interest_paid, precision)
		row.total_amount = flt(flt(row.principal_amount) + flt(row.interest_amount), precision)
		row.outstanding_amount = flt(row.total_amount - row.principal_paid - row.interest_paid, precision)
		row.status = get_row_status(row, bool(position.receipt))
		overdue = overdue or row.status == "Overdue"
		row.db_update()

	values = {
		"received_date": position.received_date,
		"last_accrual_date": position.last_accrual_date,
		"principal_paid": position.principal_paid,
		"principal_outstanding": position.principal_outstanding,
		"interest_accrued": position.interest_accrued,
		"interest_paid": position.interest_paid,
		"interest_outstanding": position.interest_outstanding,
		"total_outstanding": flt(position.principal_outstanding + position.interest_outstanding, precision),
		"total_scheduled_interest": flt(sum(flt(r.interest_amount) for r in rows), precision),
		"maturity_date": rows[-1].due_date if rows else None,
		"status": get_agreement_status(agreement.docstatus, position, overdue),
	}
	agreement.db_set(values, notify=True)


def get_row_status(row, received: bool) -> str:
	if received and row.outstanding_amount <= 0:
		return "Paid"
	if received and getdate(row.due_date) < getdate(today()):
		return "Overdue"
	return "Partly Paid" if (row.principal_paid or row.interest_paid) else "Pending"


def get_agreement_status(docstatus: int, position, overdue: bool) -> str:
	if docstatus == 2:
		return "Cancelled"
	if not position.receipt:
		return "Awaiting Funds"
	if position.principal_outstanding <= 0 and position.interest_outstanding <= 0:
		return "Closed"
	return "Overdue" if overdue else "Active"


def make_journal_entry(source, agreement, rows: list[dict], remark: str) -> str:
	"""Submit a Journal Entry for `source`. Positive `amount` is a debit, negative a credit."""
	entry = frappe.new_doc("Journal Entry")
	entry.voucher_type = "Journal Entry"
	entry.company = agreement.company
	entry.posting_date = source.get("posting_date") or source.get("to_date")
	entry.user_remark = remark
	if source.get("reference_no"):
		entry.cheque_no = source.reference_no
		entry.cheque_date = source.get("reference_date") or entry.posting_date

	cost_center = agreement.cost_center or frappe.get_cached_value(
		"Company", agreement.company, "cost_center"
	)
	for row in rows:
		amount = flt(row["amount"], get_precision(agreement.company))
		if not amount:
			continue
		line = {
			"account": row["account"],
			"cost_center": cost_center,
			"debit_in_account_currency": max(amount, 0),
			"credit_in_account_currency": max(-amount, 0),
			"user_remark": remark,
		}
		if row.get("lender"):
			line.update(party_type=agreement.lender_type, party=agreement.lender)
		entry.append("accounts", line)

	# The permission that matters is the one on the borrowing document being submitted.
	entry.flags.ignore_permissions = True
	entry.insert()
	entry.submit()
	return entry.name


def cancel_journal_entry(source) -> None:
	if not source.journal_entry:
		return
	entry = frappe.get_doc("Journal Entry", source.journal_entry)
	if entry.docstatus == 1:
		entry.flags.ignore_permissions = True
		entry.cancel()


def validate_account(account: str | None, company: str, label: str, root_type=None, account_type=None):
	"""Check that `account` can be posted to for this purpose."""
	if not account:
		return
	details = frappe.get_cached_value(
		"Account",
		account,
		["company", "is_group", "disabled", "root_type", "account_type", "account_currency"],
		as_dict=True,
	)
	company_currency = frappe.get_cached_value("Company", company, "default_currency")
	problem = None
	if details.company != company:
		problem = _("it belongs to {0}, not {1}").format(details.company, company)
	elif details.is_group:
		problem = _("it is a group account")
	elif details.disabled:
		problem = _("it is disabled")
	elif root_type and details.root_type != root_type:
		problem = _("it must be under {0}").format(_(root_type))
	elif account_type and details.account_type not in account_type:
		problem = _("its Account Type must be {0}").format(_(" or ").join(_(t) for t in account_type))
	elif details.account_currency and details.account_currency != company_currency:
		problem = _("its currency must be the company currency, {0}").format(company_currency)
	if problem:
		frappe.throw(_("{0} cannot be {1}: {2}.").format(_(label), frappe.bold(account), problem))


def validate_not_future(day, label: str):
	if getdate(day) > getdate(today()):
		frappe.throw(_("{0} cannot be in the future.").format(_(label)))
