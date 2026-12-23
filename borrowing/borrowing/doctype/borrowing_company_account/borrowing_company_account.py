# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class BorrowingCompanyAccount(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		bank_account: DF.Link | None
		company: DF.Link
		fee_account: DF.Link | None
		interest_expense_account: DF.Link
		interest_payable_account: DF.Link
		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		penalty_account: DF.Link | None
		principal_account: DF.Link
		withholding_tax_account: DF.Link | None
	# end: auto-generated types
