# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from borrowing.ledger import (
	cancel_journal_entry,
	get_accruals,
	get_position,
	get_repayments,
	lock_agreement,
	make_journal_entry,
	update_agreement,
	validate_account,
	validate_not_future,
)


class BorrowingReceipt(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		bank_account: DF.Link
		borrowing_agreement: DF.Link
		company: DF.Link | None
		fee_amount: DF.Currency
		journal_entry: DF.Link | None
		lender: DF.DynamicLink | None
		lender_name: DF.Data | None
		lender_type: DF.Link | None
		naming_series: DF.Literal["BREC-.YYYY.-.#####"]
		net_amount: DF.Currency
		posting_date: DF.Date
		principal_amount: DF.Currency
		reference_date: DF.Date | None
		reference_no: DF.Data | None
	# end: auto-generated types

	def validate(self):
		agreement = frappe.get_doc("Borrowing Agreement", self.borrowing_agreement)
		if agreement.docstatus != 1:
			frappe.throw(_("{0} must be submitted first.").format(agreement.name))
		self.company = agreement.company
		self.principal_amount = agreement.principal_amount
		self.net_amount = flt(flt(self.principal_amount) - flt(self.fee_amount), self.precision("net_amount"))
		if flt(self.fee_amount) < 0 or self.net_amount <= 0:
			frappe.throw(_("Fees Deducted by Lender must be less than the principal."))
		if self.fee_amount and not agreement.fee_account:
			frappe.throw(_("Set a Borrowing Fee Account on {0}.").format(agreement.name))
		validate_not_future(self.posting_date, "Date Received")
		validate_account(self.bank_account, self.company, "Bank / Cash Account", None, ("Bank", "Cash"))

	def before_submit(self):
		if get_position(lock_agreement(self.borrowing_agreement)).receipt:
			frappe.throw(_("The funds for {0} have already been received.").format(self.borrowing_agreement))

	def on_submit(self):
		agreement = lock_agreement(self.borrowing_agreement)
		entry = make_journal_entry(
			self,
			agreement,
			[
				{"account": self.bank_account, "amount": self.net_amount},
				{"account": agreement.fee_account, "amount": self.fee_amount},
				{"account": agreement.principal_account, "amount": -self.principal_amount, "lender": True},
			],
			_("Funds received from {0} under {1} ({2})").format(
				agreement.lender_name, agreement.name, self.name
			),
		)
		self.db_set("journal_entry", entry)
		agreement.rebuild_schedule(self.posting_date)
		update_agreement(agreement.name)

	def before_cancel(self):
		lock_agreement(self.borrowing_agreement)
		if get_repayments(self.borrowing_agreement) or get_accruals(self.borrowing_agreement):
			frappe.throw(_("Cancel the repayments and interest accruals of this agreement first."))

	def on_cancel(self):
		cancel_journal_entry(self)
		update_agreement(self.borrowing_agreement)
