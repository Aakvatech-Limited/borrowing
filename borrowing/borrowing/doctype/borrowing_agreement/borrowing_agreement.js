// Copyright (c) 2026, Aakvatech and contributors
// For license information, please see license.txt

const EXPENSE = { root_type: "Expense" };
const PAYABLE = { root_type: "Liability", account_type: "Payable" };
const ACCOUNT_FILTERS = {
	bank_account: { account_type: ["in", ["Bank", "Cash"]] },
	principal_account: PAYABLE,
	interest_payable_account: PAYABLE,
	interest_expense_account: EXPENSE,
	fee_account: EXPENSE,
	penalty_account: EXPENSE,
	withholding_tax_account: { root_type: "Liability" },
};

frappe.ui.form.on("Borrowing Agreement", {
	setup(frm) {
		frm.set_query("lender_type", () => ({ filters: { account_type: "Payable" } }));
		frm.set_query("cost_center", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
		for (const [field, filters] of Object.entries(ACCOUNT_FILTERS)) {
			frm.set_query(field, () => ({
				filters: { company: frm.doc.company, is_group: 0, ...filters },
			}));
		}
	},

	onload(frm) {
		if (frm.is_new() && frm.doc.company && !frm.doc.principal_account) {
			frm.trigger("company");
		}
	},

	refresh(frm) {
		if (frm.doc.docstatus !== 1) return;

		if (frm.doc.status === "Awaiting Funds") {
			if (frappe.model.can_create("Borrowing Receipt")) {
				frm.add_custom_button(__("Receive Funds"), () =>
					frm.events.make(frm, "make_receipt")
				).addClass("btn-primary");
			}
			return;
		}

		if (["Active", "Overdue"].includes(frm.doc.status)) {
			if (frappe.model.can_create("Borrowing Repayment")) {
				frm.add_custom_button(__("Make Repayment"), () =>
					frm.events.make(frm, "make_repayment")
				).addClass("btn-primary");
			}
			if (frappe.model.can_submit("Borrowing Interest Accrual")) {
				frm.add_custom_button(__("Accrue Interest"), () => frm.events.accrue(frm));
			}
		}
		frm.add_custom_button(
			__("General Ledger"),
			() => {
				frappe.route_options = {
					company: frm.doc.company,
					party_type: frm.doc.lender_type,
					party: [frm.doc.lender],
					from_date: frm.doc.received_date,
					to_date: frappe.datetime.get_today(),
				};
				frappe.set_route("query-report", "General Ledger");
			},
			__("View")
		);
		frm.events.show_balances(frm);
	},

	async company(frm) {
		if (!frm.doc.company) return;
		const { message } = await frappe.call({
			method: "borrowing.borrowing.doctype.borrowing_settings.borrowing_settings.get_company_accounts",
			args: { company: frm.doc.company },
		});
		for (const field of Object.keys(ACCOUNT_FILTERS)) {
			frm.set_value(field, message?.[field] || null);
		}
		frm.set_value("cost_center", null);
	},

	lender_type(frm) {
		frm.set_value("lender", null);
	},

	make(frm, method) {
		frappe.model.open_mapped_doc({
			method: `borrowing.borrowing.doctype.borrowing_agreement.borrowing_agreement.${method}`,
			frm,
		});
	},

	accrue(frm) {
		frappe.prompt(
			{
				fieldname: "to_date",
				fieldtype: "Date",
				label: __("Accrue Up To"),
				default: frappe.datetime.get_today(),
				reqd: 1,
				description: __("Interest is accrued up to {0}.", [
					frappe.datetime.str_to_user(frm.doc.last_accrual_date),
				]),
			},
			async ({ to_date }) => {
				const { message } = await frm.call("accrue_interest", { to_date });
				frappe.show_alert({
					message: message?.length
						? __("Interest posted: {0}", [message.join(", ")])
						: __("There was no interest to accrue."),
					indicator: message?.length ? "green" : "blue",
				});
				frm.reload_doc();
			},
			__("Accrue Interest"),
			__("Post Interest")
		);
	},

	show_balances(frm) {
		const currency = frappe.get_doc(":Company", frm.doc.company)?.default_currency;
		const money = (value) => format_currency(value, currency);
		frm.dashboard.add_indicator(
			__("Principal Outstanding: {0}", [money(frm.doc.principal_outstanding)]),
			frm.doc.principal_outstanding ? "blue" : "green"
		);
		frm.dashboard.add_indicator(
			__("Interest Payable: {0}", [money(frm.doc.interest_outstanding)]),
			frm.doc.interest_outstanding ? "orange" : "green"
		);
	},
});
