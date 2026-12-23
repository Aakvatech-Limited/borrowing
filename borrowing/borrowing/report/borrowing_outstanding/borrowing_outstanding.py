# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_months, flt, getdate, today

from borrowing.report_utils import agreement_columns, currency_column, get_agreements


def execute(filters=None):
	filters = frappe._dict(filters or {})
	statuses = ["Active", "Overdue"] + (["Closed"] if filters.include_closed else [])
	data = get_agreements(
		filters,
		[
			"status",
			"interest_rate",
			"maturity_date",
			"principal_amount",
			"principal_outstanding",
			"interest_outstanding",
			"total_outstanding",
			"last_accrual_date",
		],
		statuses,
	)
	later = get_principal_due_later([row.agreement for row in data])
	for row in data:
		row.non_current = flt(later.get(row.agreement))
		row.current = flt(row.principal_outstanding) - row.non_current
	return get_columns(), data


def get_principal_due_later(agreements: list[str]) -> dict:
	"""Unpaid principal falling due more than twelve months from today, by agreement."""
	if not agreements:
		return {}
	limit = getdate(add_months(today(), 12))
	result = {}
	for row in frappe.get_all(
		"Borrowing Repayment Schedule",
		filters={"parenttype": "Borrowing Agreement", "parent": ["in", agreements], "due_date": [">", limit]},
		fields=["parent", "principal_amount", "principal_paid"],
	):
		result[row.parent] = result.get(row.parent, 0) + flt(row.principal_amount) - flt(row.principal_paid)
	return result


def get_columns():
	return [
		*agreement_columns(),
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 90},
		{
			"fieldname": "interest_rate",
			"label": _("Rate %"),
			"fieldtype": "Float",
			"precision": 2,
			"width": 80,
			"disable_total": 1,
		},
		{"fieldname": "maturity_date", "label": _("Maturity"), "fieldtype": "Date", "width": 110},
		currency_column("principal_amount", _("Borrowed")),
		currency_column("principal_outstanding", _("Principal Outstanding"), 160),
		currency_column("current", _("Due Within 12 Months"), 160),
		currency_column("non_current", _("Due After 12 Months"), 160),
		currency_column("interest_outstanding", _("Interest Payable")),
		currency_column("total_outstanding", _("Total Outstanding"), 150),
		{
			"fieldname": "last_accrual_date",
			"label": _("Interest Accrued Up To"),
			"fieldtype": "Date",
			"width": 160,
		},
	]
