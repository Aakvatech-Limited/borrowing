// Copyright (c) 2026, Aakvatech and contributors
// For license information, please see license.txt

frappe.ui.form.on("Borrowing Settings", {
	setup(frm) {
		const expense = { root_type: "Expense" };
		const payable = { root_type: "Liability", account_type: "Payable" };
		const filters = {
			bank_account: { account_type: ["in", ["Bank", "Cash"]] },
			principal_account: payable,
			interest_payable_account: payable,
			interest_expense_account: expense,
			fee_account: expense,
			penalty_account: expense,
			withholding_tax_account: { root_type: "Liability" },
		};
		for (const [field, extra] of Object.entries(filters)) {
			frm.set_query(field, "company_accounts", (doc, cdt, cdn) => ({
				filters: { company: locals[cdt][cdn].company, is_group: 0, ...extra },
			}));
		}
	},

	refresh(frm) {
		frm.add_custom_button(__("Create Default Accounts"), () => {
			frappe.prompt(
				{
					fieldname: "company",
					fieldtype: "Link",
					options: "Company",
					label: __("Company"),
					default: frappe.defaults.get_user_default("Company"),
					reqd: 1,
					description: __(
						"Adds any missing borrowing accounts to this company's chart of accounts and lists them here."
					),
				},
				async ({ company }) => {
					await frappe.call({
						method: "borrowing.borrowing.doctype.borrowing_settings.borrowing_settings.create_default_accounts",
						args: { company },
						freeze: true,
					});
					frm.reload_doc();
				},
				__("Create Default Accounts"),
				__("Create")
			);
		});
	},
});
