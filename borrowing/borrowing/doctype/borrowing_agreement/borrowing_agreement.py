# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from borrowing.borrowing.doctype.borrowing_settings.borrowing_settings import (
	get_company_accounts,
	validate_borrowing_accounts,
)
from borrowing.interest import build_schedule
from borrowing.ledger import (
	accrue_interest_until,
	get_precision,
	lock_agreement,
	update_agreement,
	validate_not_future,
)


class BorrowingAgreement(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from borrowing.borrowing.doctype.borrowing_repayment_schedule.borrowing_repayment_schedule import (
			BorrowingRepaymentSchedule,
		)

		agreement_date: DF.Date
		amended_from: DF.Link | None
		bank_account: DF.Link | None
		company: DF.Link
		cost_center: DF.Link | None
		day_count_basis: DF.Literal["Actual/365", "Actual/360", "30/360"]
		expected_receipt_date: DF.Date
		fee_account: DF.Link | None
		first_repayment_date: DF.Date | None
		interest_accrued: DF.Currency
		interest_expense_account: DF.Link
		interest_outstanding: DF.Currency
		interest_paid: DF.Currency
		interest_payable_account: DF.Link
		interest_rate: DF.Percent
		last_accrual_date: DF.Date | None
		lender: DF.DynamicLink
		lender_name: DF.Data | None
		lender_reference: DF.Data | None
		lender_type: DF.Link
		maturity_date: DF.Date | None
		naming_series: DF.Literal["BOR-.YYYY.-.#####"]
		number_of_instalments: DF.Int
		penalty_account: DF.Link | None
		principal_account: DF.Link
		principal_amount: DF.Currency
		principal_outstanding: DF.Currency
		principal_paid: DF.Currency
		purpose: DF.SmallText | None
		received_date: DF.Date | None
		repayment_frequency: DF.Literal["Monthly", "Quarterly", "Half-Yearly", "Yearly"]
		repayment_method: DF.Literal["Equal Principal", "Equal Instalments", "Principal at Maturity"]
		repayment_schedule: DF.Table[BorrowingRepaymentSchedule]
		status: DF.Literal["Draft", "Awaiting Funds", "Active", "Overdue", "Closed", "Cancelled"]
		total_outstanding: DF.Currency
		total_scheduled_interest: DF.Currency
		withholding_tax_account: DF.Link | None
		withholding_tax_rate: DF.Percent
	# end: auto-generated types

	def validate(self):
		self.set_default_accounts()
		self.validate_lender()
		self.validate_terms()
		validate_borrowing_accounts(self, self.company)
		self.set_schedule(self.expected_receipt_date)
		self.status = "Draft"

	def on_submit(self):
		update_agreement(self.name)
		self.reload()

	def on_cancel(self):
		self.db_set("status", "Cancelled")

	def set_default_accounts(self):
		for fieldname, account in get_company_accounts(self.company).items():
			if not self.get(fieldname):
				self.set(fieldname, account)
		if not self.cost_center:
			self.cost_center = frappe.get_cached_value("Company", self.company, "cost_center")

		missing = [
			_(self.meta.get_label(field))
			for field in ("principal_account", "interest_payable_account", "interest_expense_account")
			if not self.get(field)
		]
		if missing:
			frappe.throw(
				_("Set {0} here, or set defaults for {1} in Borrowing Settings.").format(
					", ".join(missing), self.company
				),
				title=_("Accounts Missing"),
			)

	def validate_lender(self):
		if frappe.get_cached_value("Party Type", self.lender_type, "account_type") != "Payable":
			frappe.throw(_("Lender Type must be a payable party type, such as Supplier or Shareholder."))
		title_field = frappe.get_meta(self.lender_type).get_title_field()
		self.lender_name = frappe.db.get_value(self.lender_type, self.lender, title_field) or self.lender

	def validate_terms(self):
		if flt(self.principal_amount) <= 0:
			frappe.throw(_("Principal Amount must be more than zero."))
		if not 1 <= self.number_of_instalments <= 600:
			frappe.throw(_("Number of Instalments must be between 1 and 600."))
		if flt(self.withholding_tax_rate) >= 100:
			frappe.throw(_("Withholding Tax on Interest must be less than 100%."))
		if flt(self.withholding_tax_rate) and not self.withholding_tax_account:
			frappe.throw(_("Withholding Tax Payable Account is required when withholding tax applies."))

	def set_schedule(self, start_date):
		if self.first_repayment_date and getdate(self.first_repayment_date) <= getdate(start_date):
			frappe.throw(
				_("First Repayment Date must be after the date the funds are received, {0}.").format(
					frappe.format(start_date, "Date")
				)
			)
		precision = get_precision(self.company)
		self.set("repayment_schedule", [])
		for row in build_schedule(
			flt(self.principal_amount, precision),
			self.interest_rate,
			self.day_count_basis,
			self.repayment_method,
			self.repayment_frequency,
			self.number_of_instalments,
			start_date,
			self.first_repayment_date,
			precision,
		):
			total = flt(row["principal_amount"] + row["interest_amount"], precision)
			self.append(
				"repayment_schedule",
				{**row, "total_amount": total, "outstanding_amount": total, "status": "Pending"},
			)
		self.maturity_date = self.repayment_schedule[-1].due_date
		self.total_scheduled_interest = flt(
			sum(row.interest_amount for row in self.repayment_schedule), precision
		)

	def rebuild_schedule(self, start_date):
		"""Work the schedule out again from the day the funds arrived. For submitted agreements."""
		self.set_schedule(start_date)
		for row in self.repayment_schedule:
			row.docstatus = self.docstatus
		self.update_child_table("repayment_schedule")

	@frappe.whitelist(methods=["POST"])
	def accrue_interest(self, to_date: str) -> list[str]:
		"""Post interest up to `to_date`."""
		self.check_permission("submit")
		frappe.has_permission("Borrowing Interest Accrual", "submit", throw=True)
		if self.docstatus != 1:
			frappe.throw(_("Submit the agreement first."))
		validate_not_future(to_date, "Accrue Up To")
		return accrue_interest_until(lock_agreement(self.name), to_date)


def make_from_agreement(doctype: str, agreement: str):
	source = frappe.get_doc("Borrowing Agreement", agreement)
	source.check_permission("read")
	frappe.has_permission(doctype, "create", throw=True)
	if source.docstatus != 1:
		frappe.throw(_("Submit the agreement first."))
	doc = frappe.new_doc(doctype)
	doc.borrowing_agreement = source.name
	for field in ("lender_type", "lender", "lender_name", "company", "bank_account"):
		doc.set(field, source.get(field))
	return source, doc


@frappe.whitelist()
def make_receipt(source_name: str, target_doc: str | None = None) -> Document:
	source, doc = make_from_agreement("Borrowing Receipt", source_name)
	doc.principal_amount = doc.net_amount = source.principal_amount
	return doc


@frappe.whitelist()
def make_repayment(source_name: str, target_doc: str | None = None) -> Document:
	from borrowing.borrowing.doctype.borrowing_repayment.borrowing_repayment import get_amounts_due

	source, doc = make_from_agreement("Borrowing Repayment", source_name)
	doc.withholding_tax_rate = source.withholding_tax_rate
	due = get_amounts_due(source.name, doc.posting_date or frappe.utils.today())
	doc.update(due)
	doc.amount = due["instalment_due"]
	return doc
