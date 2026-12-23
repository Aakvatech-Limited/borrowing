# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_months, date_diff, flt, formatdate, get_first_day, getdate

from borrowing.report_utils import agreement_columns, currency_column


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date must be before To Date."))
	if date_diff(filters.to_date, filters.from_date) > 1100:
		frappe.throw(_("Choose a period of three years or less."))

	months = get_months(filters.from_date, filters.to_date)
	rows = {}
	for accrual in frappe.get_list(
		"Borrowing Interest Accrual",
		filters={
			"docstatus": 1,
			"company": filters.company,
			"to_date": ["between", [filters.from_date, filters.to_date]],
		},
		fields=["borrowing_agreement", "lender_name", "company", "to_date", "interest_amount"],
		order_by="borrowing_agreement asc, to_date asc",
		limit_page_length=0,
	):
		row = rows.setdefault(
			accrual.borrowing_agreement,
			{
				"agreement": accrual.borrowing_agreement,
				"lender_name": accrual.lender_name,
				"company": accrual.company,
				"total": 0,
				**{key: 0 for key in months},
			},
		)
		key = month_key(accrual.to_date)
		row[key] = flt(row[key] + accrual.interest_amount)
		row["total"] = flt(row["total"] + accrual.interest_amount)

	columns = [
		*agreement_columns(),
		*(currency_column(key, label, 130) for key, label in months.items()),
		currency_column("total", _("Total")),
	]
	return columns, list(rows.values())


def month_key(day) -> str:
	return getdate(day).strftime("m_%Y_%m")


def get_months(from_date, to_date) -> dict[str, str]:
	months = {}
	current = getdate(get_first_day(from_date))
	while current <= getdate(to_date):
		months[month_key(current)] = formatdate(current, "MMM yyyy")
		current = getdate(add_months(current, 1))
	return months
