# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from borrowing.ledger import validate_account

ACCOUNT_FIELDS = (
	"bank_account",
	"principal_account",
	"interest_payable_account",
	"interest_expense_account",
	"fee_account",
	"penalty_account",
	"withholding_tax_account",
)

# fieldname: (account name, root type, account type, group accounts to prefer as the parent)
DEFAULT_ACCOUNTS = {
	"principal_account": (
		"Borrowings Principal Payable",
		"Liability",
		"Payable",
		("Loans (Liabilities)", "Current Liabilities"),
	),
	"interest_payable_account": (
		"Borrowings Interest Payable",
		"Liability",
		"Payable",
		("Accounts Payable", "Current Liabilities"),
	),
	"interest_expense_account": ("Interest on Borrowings", "Expense", None, ("Indirect Expenses",)),
	"fee_account": ("Borrowing Fees", "Expense", None, ("Indirect Expenses",)),
	"penalty_account": ("Borrowing Penalties", "Expense", None, ("Indirect Expenses",)),
	"withholding_tax_account": (
		"Withholding Tax on Interest Payable",
		"Liability",
		"Tax",
		("Duties and Taxes", "Current Liabilities"),
	),
}


class BorrowingSettings(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from borrowing.borrowing.doctype.borrowing_company_account.borrowing_company_account import (
			BorrowingCompanyAccount,
		)

		automatic_interest_accrual: DF.Check
		company_accounts: DF.Table[BorrowingCompanyAccount]
	# end: auto-generated types

	def validate(self):
		companies = set()
		for row in self.company_accounts:
			if row.company in companies:
				frappe.throw(_("Row {0}: {1} is listed more than once.").format(row.idx, row.company))
			companies.add(row.company)
			validate_borrowing_accounts(row, row.company)


def validate_borrowing_accounts(doc, company: str):
	payable = {"root_type": "Liability", "account_type": ("Payable",)}
	expense = {"root_type": "Expense"}
	rules = {
		"bank_account": {"account_type": ("Bank", "Cash")},
		"principal_account": payable,
		"interest_payable_account": payable,
		"interest_expense_account": expense,
		"fee_account": expense,
		"penalty_account": expense,
		"withholding_tax_account": {"root_type": "Liability"},
	}
	for fieldname, rule in rules.items():
		validate_account(doc.get(fieldname), company, doc.meta.get_label(fieldname), **rule)


@frappe.whitelist()
def get_company_accounts(company: str) -> dict:
	"""The default accounts to copy to a new agreement."""
	frappe.has_permission("Borrowing Agreement", "read", throw=True)
	settings = frappe.get_cached_doc("Borrowing Settings")
	for row in settings.company_accounts:
		if row.company == company:
			return {field: row.get(field) for field in ACCOUNT_FIELDS}
	return {}


@frappe.whitelist(methods=["POST"])
def create_default_accounts(company: str) -> None:
	"""Create any missing borrowing accounts for `company` and record them in the settings."""
	frappe.has_permission("Borrowing Settings", "write", throw=True)
	frappe.has_permission("Account", "create", throw=True)
	frappe.has_permission("Company", "read", company, throw=True)

	settings = frappe.get_doc("Borrowing Settings")
	row = next((r for r in settings.company_accounts if r.company == company), None)
	if not row:
		row = settings.append("company_accounts", {"company": company})
	for fieldname, definition in DEFAULT_ACCOUNTS.items():
		if not row.get(fieldname):
			row.set(fieldname, get_or_create_account(company, *definition))
	if not row.bank_account:
		row.bank_account = frappe.get_cached_value("Company", company, "default_bank_account")
	settings.save()


def get_or_create_account(company, account_name, root_type, account_type, parents) -> str:
	existing = frappe.db.get_value(
		"Account", {"company": company, "account_name": account_name, "is_group": 0}, "name"
	)
	if existing:
		return existing

	groups = {"company": company, "is_group": 1, "root_type": root_type}
	parent = None
	for name in parents:
		parent = parent or frappe.db.get_value("Account", {**groups, "account_name": name}, "name")
	# A chart with other names still has a root of this type.
	parent = parent or frappe.db.get_value("Account", groups, "name", order_by="lft asc")
	if not parent:
		frappe.throw(
			_("{0} has no {1} group account to add {2} to.").format(company, root_type, account_name)
		)

	account = frappe.new_doc("Account")
	account.update(
		{
			"account_name": account_name,
			"company": company,
			"parent_account": parent,
			"account_type": account_type,
			"account_currency": frappe.get_cached_value("Company", company, "default_currency"),
		}
	)
	account.insert()
	return account.name
