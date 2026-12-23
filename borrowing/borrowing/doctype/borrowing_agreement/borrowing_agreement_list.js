// Copyright (c) 2026, Aakvatech and contributors
// For license information, please see license.txt

frappe.listview_settings["Borrowing Agreement"] = {
	add_fields: ["status"],
	has_indicator_for_draft: true,
	get_indicator(doc) {
		const colors = {
			Draft: "gray",
			"Awaiting Funds": "orange",
			Active: "blue",
			Overdue: "red",
			Closed: "green",
			Cancelled: "red",
		};
		return [__(doc.status), colors[doc.status] || "gray", `status,=,${doc.status}`];
	},
};
