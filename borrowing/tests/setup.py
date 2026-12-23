# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import now_datetime


def before_tests():
	"""Finish the setup wizard on a fresh site, so masters such as Party Type exist."""
	if frappe.db.a_row_exists("Company"):
		return

	from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

	year = now_datetime().year
	setup_complete(
		{
			"currency": "TZS",
			"full_name": "Test User",
			"company_name": "Borrowing Demo",
			"company_abbr": "BD",
			"timezone": "Africa/Dar_es_Salaam",
			"country": "Tanzania",
			"fy_start_date": f"{year}-01-01",
			"fy_end_date": f"{year}-12-31",
			"language": "English",
			"chart_of_accounts": "Standard",
		}
	)
	frappe.db.commit()  # nosemgrep: test setup
