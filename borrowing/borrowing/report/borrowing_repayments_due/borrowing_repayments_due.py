# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import date_diff, flt, today

from borrowing.report_utils import agreement_columns, currency_column, get_agreements


def execute(filters=None):
	filters = frappe._dict(filters or {})
	agreements = {row.agreement: row for row in get_agreements(filters, [], ["Active", "Overdue"])}
	if not agreements:
		return get_columns(), []

	data = []
	for row in frappe.get_all(
		"Borrowing Repayment Schedule",
		filters={
			"parenttype": "Borrowing Agreement",
			"parent": ["in", list(agreements)],
			"due_date": ["<=", filters.to_date],
			"outstanding_amount": [">", 0],
		},
		fields=[
			"parent",
			"due_date",
			"principal_amount",
			"principal_paid",
			"interest_amount",
			"interest_paid",
			"outstanding_amount",
		],
		order_by="due_date asc, parent asc",
	):
		days = date_diff(today(), row.due_date)
		data.append(
			{
				**agreements[row.parent],
				"due_date": row.due_date,
				"days_overdue": max(days, 0),
				"ageing": get_ageing(days),
				"principal_due": flt(row.principal_amount) - flt(row.principal_paid),
				"interest_due": flt(row.interest_amount) - flt(row.interest_paid),
				"total_due": row.outstanding_amount,
			}
		)
	return get_columns(), data


def get_ageing(days_overdue: int) -> str:
	if days_overdue > 0:
		return _("Overdue")
	for limit in (30, 60, 90):
		if -days_overdue <= limit:
			return _("Due within {0} days").format(limit)
	return _("Due later")


def get_columns():
	return [
		{"fieldname": "due_date", "label": _("Due Date"), "fieldtype": "Date", "width": 110},
		{"fieldname": "ageing", "label": _("When"), "fieldtype": "Data", "width": 170},
		*agreement_columns(),
		currency_column("principal_due", _("Principal Due")),
		currency_column("interest_due", _("Interest Due")),
		currency_column("total_due", _("Total Due")),
		{
			"fieldname": "days_overdue",
			"label": _("Days Overdue"),
			"fieldtype": "Int",
			"width": 110,
			"disable_total": 1,
		},
	]
