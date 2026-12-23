# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _


def currency_column(fieldname: str, label: str, width: int = 140) -> dict:
	return {
		"fieldname": fieldname,
		"label": label,
		"fieldtype": "Currency",
		"options": "Company:company:default_currency",
		"width": width,
	}


def agreement_columns() -> list[dict]:
	return [
		{
			"fieldname": "agreement",
			"label": _("Agreement"),
			"fieldtype": "Link",
			"options": "Borrowing Agreement",
			"width": 160,
		},
		{"fieldname": "lender_name", "label": _("Lender"), "fieldtype": "Data", "width": 180},
	]


def get_agreements(filters, fields: list[str], statuses: list[str]) -> list:
	"""Agreements the user may read, narrowed by the filters every report shares."""
	conditions = {"docstatus": 1, "company": filters.company, "status": ["in", statuses]}
	if filters.get("lender"):
		conditions["lender_name"] = ["like", f"%{filters.lender}%"]
	return frappe.get_list(
		"Borrowing Agreement",
		filters=conditions,
		fields=["name as agreement", "lender_name", "company", *fields],
		order_by="maturity_date asc, name asc",
		limit_page_length=0,
	)
