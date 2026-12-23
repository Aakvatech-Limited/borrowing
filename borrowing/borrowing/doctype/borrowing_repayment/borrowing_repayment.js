// Copyright (c) 2026, Aakvatech and contributors
// For license information, please see license.txt

frappe.ui.form.on("Borrowing Repayment", {
	setup(frm) {
		frm.set_query("borrowing_agreement", () => ({
			filters: { docstatus: 1, status: ["in", ["Active", "Overdue"]] },
		}));
		frm.set_query("bank_account", () => ({
			filters: {
				company: frm.doc.company,
				is_group: 0,
				account_type: ["in", ["Bank", "Cash"]],
			},
		}));
	},

	refresh(frm) {
		if (frm.doc.docstatus !== 0 || !frm.doc.borrowing_agreement) return;
		frm.add_custom_button(__("Pay Instalments Due"), () =>
			frm.set_value("amount", flt(frm.doc.instalment_due) + flt(frm.doc.penalty_amount))
		);
		frm.add_custom_button(__("Settle in Full"), () =>
			frm.set_value("amount", flt(frm.doc.payoff_amount) + flt(frm.doc.penalty_amount))
		);
	},

	borrowing_agreement: set_amounts_due,
	posting_date: set_amounts_due,
});

async function set_amounts_due(frm) {
	if (frm.doc.docstatus !== 0 || !frm.doc.borrowing_agreement || !frm.doc.posting_date) return;
	const { message } = await frappe.call({
		method: "borrowing.borrowing.doctype.borrowing_repayment.borrowing_repayment.get_amounts_due",
		args: {
			borrowing_agreement: frm.doc.borrowing_agreement,
			posting_date: frm.doc.posting_date,
		},
	});
	await frm.set_value(message);
	if (!frm.doc.amount) frm.set_value("amount", message.instalment_due);
	frm.refresh();
}
