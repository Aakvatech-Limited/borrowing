// Copyright (c) 2026, Aakvatech and contributors
// For license information, please see license.txt

frappe.ui.form.on("Borrowing Receipt", {
	setup(frm) {
		frm.set_query("borrowing_agreement", () => ({
			filters: { docstatus: 1, status: "Awaiting Funds" },
		}));
		frm.set_query("bank_account", () => ({
			filters: {
				company: frm.doc.company,
				is_group: 0,
				account_type: ["in", ["Bank", "Cash"]],
			},
		}));
	},

	principal_amount: set_net_amount,
	fee_amount: set_net_amount,
});

function set_net_amount(frm) {
	frm.set_value("net_amount", flt(frm.doc.principal_amount) - flt(frm.doc.fee_amount));
}
