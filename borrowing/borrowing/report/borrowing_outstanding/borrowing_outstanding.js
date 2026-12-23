// Copyright (c) 2026, Aakvatech and contributors
// For license information, please see license.txt

frappe.query_reports["Borrowing Outstanding"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
		},
		{ fieldname: "lender", label: __("Lender"), fieldtype: "Data" },
		{ fieldname: "include_closed", label: __("Include Closed"), fieldtype: "Check" },
	],
};
