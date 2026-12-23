# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from borrowing.ledger import (
	cancel_journal_entry,
	get_accruals,
	get_position,
	get_repayments,
	interest_to_accrue,
	lock_agreement,
	make_journal_entry,
	update_agreement,
	validate_not_future,
)


class BorrowingInterestAccrual(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		borrowing_agreement: DF.Link
		company: DF.Link | None
		from_date: DF.Date | None
		interest_amount: DF.Currency
		interest_rate: DF.Percent
		journal_entry: DF.Link | None
		lender: DF.DynamicLink | None
		lender_name: DF.Data | None
		lender_type: DF.Link | None
		naming_series: DF.Literal["BINT-.YYYY.-.#####"]
		principal_outstanding: DF.Currency
		to_date: DF.Date
	# end: auto-generated types

	def validate(self):
		self.set_interest(frappe.get_doc("Borrowing Agreement", self.borrowing_agreement))

	def before_submit(self):
		self.set_interest(lock_agreement(self.borrowing_agreement))

	def set_interest(self, agreement):
		position = get_position(agreement)
		if agreement.docstatus != 1 or not position.receipt:
			frappe.throw(_("Interest starts once the funds for {0} are received.").format(agreement.name))
		validate_not_future(self.to_date, "Accrued Up To")
		if getdate(self.to_date) <= position.last_accrual_date:
			frappe.throw(
				_("Interest is already accrued up to {0}.").format(
					frappe.format(position.last_accrual_date, "Date")
				)
			)
		self.company = agreement.company
		self.from_date = position.last_accrual_date
		self.interest_rate = agreement.interest_rate
		self.principal_outstanding = position.principal_outstanding
		self.interest_amount = interest_to_accrue(agreement, position, self.to_date)
		if self.interest_amount <= 0:
			frappe.throw(_("There is no interest to accrue."))

	def on_submit(self):
		agreement = lock_agreement(self.borrowing_agreement)
		entry = make_journal_entry(
			self,
			agreement,
			[
				{"account": agreement.interest_expense_account, "amount": self.interest_amount},
				{
					"account": agreement.interest_payable_account,
					"amount": -self.interest_amount,
					"lender": True,
				},
			],
			_("Interest on {0} from {1} to {2} ({3})").format(
				agreement.name, self.from_date, self.to_date, self.name
			),
		)
		self.db_set("journal_entry", entry)
		update_agreement(agreement.name)

	def before_cancel(self):
		lock_agreement(self.borrowing_agreement)
		if get_accruals(self.borrowing_agreement)[-1].name != self.name:
			frappe.throw(_("Cancel the later interest accruals first."))
		later = [
			r.name
			for r in get_repayments(self.borrowing_agreement)
			if getdate(r.posting_date) >= getdate(self.to_date)
		]
		if later:
			frappe.throw(_("Cancel these repayments first: {0}").format(", ".join(later)))

	def on_cancel(self):
		cancel_journal_entry(self)
		update_agreement(self.borrowing_agreement)
