# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe


def has_app_permission() -> bool:
	"""Whether the user sees Borrowing on the apps screen."""
	return bool(frappe.has_permission("Borrowing Agreement", "read"))
