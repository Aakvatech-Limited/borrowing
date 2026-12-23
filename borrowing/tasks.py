# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_days, get_first_day, today

from borrowing.ledger import accrue_interest_until, lock_agreement, update_agreement


def daily():
	"""Post last month's interest if it is due, then refresh balances and overdue status."""
	accrue = frappe.db.get_single_value("Borrowing Settings", "automatic_interest_accrual")
	month_end = add_days(get_first_day(today()), -1)

	for name in frappe.get_all(
		"Borrowing Agreement", filters={"docstatus": 1, "status": ["in", ["Active", "Overdue"]]}, pluck="name"
	):
		try:
			if accrue:
				accrue_interest_until(lock_agreement(name), month_end)
			update_agreement(name)
			frappe.db.commit()  # nosemgrep: each agreement stands alone, one failure must not undo the rest
		except Exception:
			frappe.db.rollback()
			frappe.log_error(
				title=f"Borrowing: daily processing failed for {name}",
				reference_doctype="Borrowing Agreement",
				reference_name=name,
			)
			frappe.db.commit()  # nosemgrep: keep the error log
