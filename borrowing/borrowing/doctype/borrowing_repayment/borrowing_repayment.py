# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from borrowing.ledger import (
	accrue_interest_until,
	cancel_journal_entry,
	get_position,
	interest_to_accrue,
	lock_agreement,
	make_journal_entry,
	update_agreement,
	validate_account,
	validate_not_future,
)


class BorrowingRepayment(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		amount: DF.Currency
		bank_account: DF.Link
		borrowing_agreement: DF.Link
		company: DF.Link | None
		instalment_due: DF.Currency
		interest_paid: DF.Currency
		journal_entry: DF.Link | None
		lender: DF.DynamicLink | None
		lender_name: DF.Data | None
		lender_type: DF.Link | None
		naming_series: DF.Literal["BREP-.YYYY.-.#####"]
		net_amount: DF.Currency
		payoff_amount: DF.Currency
		penalty_amount: DF.Currency
		posting_date: DF.Date
		principal_paid: DF.Currency
		reference_date: DF.Date | None
		reference_no: DF.Data | None
		withholding_tax_amount: DF.Currency
		withholding_tax_rate: DF.Percent
	# end: auto-generated types

	def validate(self):
		agreement = frappe.get_doc("Borrowing Agreement", self.borrowing_agreement)
		self.company = agreement.company
		self.withholding_tax_rate = agreement.withholding_tax_rate
		validate_not_future(self.posting_date, "Payment Date")
		validate_account(self.bank_account, self.company, "Bank / Cash Account", None, ("Bank", "Cash"))
		self.allocate(agreement)

	def before_submit(self):
		# Interest up to the payment date is posted first, so the payment settles a real balance.
		agreement = lock_agreement(self.borrowing_agreement)
		self.allocate(agreement)
		accrue_interest_until(agreement, self.posting_date)

	def allocate(self, agreement):
		"""Split the payment: penalty first, then interest, then principal."""
		position = get_position(agreement)
		if agreement.docstatus != 1 or not position.receipt:
			frappe.throw(_("The funds for {0} have not been received yet.").format(agreement.name))
		if getdate(self.posting_date) < position.last_entry_date:
			frappe.throw(
				_(
					"Payment Date cannot be before {0}, the last interest accrual or repayment on this agreement. Cancel later entries first to record an earlier payment."
				).format(frappe.format(position.last_entry_date, "Date"))
			)

		precision = position.precision
		due = calculate_amounts_due(agreement, position, self.posting_date)
		self.update(due)
		amount, penalty = flt(self.amount, precision), flt(self.penalty_amount, precision)
		if amount <= 0:
			frappe.throw(_("Amount Settled must be more than zero."))
		if not 0 <= penalty <= amount:
			frappe.throw(_("Penalty Included must be between zero and the amount settled."))
		if penalty and not agreement.penalty_account:
			frappe.throw(_("Set a Penalty Account on {0}.").format(agreement.name))

		remaining = flt(amount - penalty, precision)
		if remaining > due["payoff_amount"]:
			frappe.throw(
				_(
					"The payment is more than is owed. Principal and interest on this date come to {0}."
				).format(frappe.format(due["payoff_amount"], {"fieldtype": "Currency"}))
			)
		interest_due = flt(
			position.interest_outstanding + interest_to_accrue(agreement, position, self.posting_date),
			precision,
		)
		self.interest_paid = min(remaining, interest_due)
		self.principal_paid = flt(remaining - self.interest_paid, precision)
		self.withholding_tax_amount = flt(
			self.interest_paid * flt(self.withholding_tax_rate) / 100, precision
		)
		self.net_amount = flt(amount - self.withholding_tax_amount, precision)

	def on_submit(self):
		agreement = lock_agreement(self.borrowing_agreement)
		entry = make_journal_entry(
			self,
			agreement,
			[
				{"account": agreement.principal_account, "amount": self.principal_paid, "lender": True},
				{"account": agreement.interest_payable_account, "amount": self.interest_paid, "lender": True},
				{"account": agreement.penalty_account, "amount": self.penalty_amount},
				{"account": agreement.withholding_tax_account, "amount": -self.withholding_tax_amount},
				{"account": self.bank_account, "amount": -self.net_amount},
			],
			_("Repayment to {0} under {1} ({2})").format(agreement.lender_name, agreement.name, self.name),
		)
		self.db_set("journal_entry", entry)
		update_agreement(agreement.name)

	def before_cancel(self):
		position = get_position(lock_agreement(self.borrowing_agreement))
		if position.repayments[-1].name != self.name:
			frappe.throw(_("Cancel the later repayments first."))
		if position.last_accrual_date > getdate(self.posting_date):
			frappe.throw(_("Cancel the interest accruals posted after this repayment first."))

	def on_cancel(self):
		cancel_journal_entry(self)
		update_agreement(self.borrowing_agreement)


def calculate_amounts_due(agreement, position, posting_date) -> dict:
	posting_date = getdate(posting_date)
	payoff = (
		position.principal_outstanding
		+ position.interest_outstanding
		+ interest_to_accrue(agreement, position, posting_date)
	)
	instalments = sum(
		flt(row.outstanding_amount)
		for row in agreement.repayment_schedule
		if getdate(row.due_date) <= posting_date
	)
	payoff = flt(payoff, position.precision)
	return {
		"payoff_amount": payoff,
		"instalment_due": min(flt(instalments, position.precision), payoff),
	}


@frappe.whitelist()
def get_amounts_due(borrowing_agreement: str, posting_date: str) -> dict:
	"""What falls due by, and what would settle everything on, `posting_date`."""
	agreement = frappe.get_doc("Borrowing Agreement", borrowing_agreement)
	agreement.check_permission("read")
	return calculate_amounts_due(agreement, get_position(agreement), posting_date)
