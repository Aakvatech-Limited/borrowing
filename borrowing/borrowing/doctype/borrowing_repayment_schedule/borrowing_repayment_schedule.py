# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class BorrowingRepaymentSchedule(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		due_date: DF.Date | None
		interest_amount: DF.Currency
		interest_paid: DF.Currency
		outstanding_amount: DF.Currency
		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		principal_amount: DF.Currency
		principal_paid: DF.Currency
		status: DF.Literal["Pending", "Partly Paid", "Paid", "Overdue"]
		total_amount: DF.Currency
	# end: auto-generated types
