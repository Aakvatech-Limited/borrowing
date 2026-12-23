# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, flt, get_first_day, getdate, today

from borrowing.borrowing.doctype.borrowing_agreement.borrowing_agreement import make_receipt, make_repayment
from borrowing.borrowing.doctype.borrowing_settings.borrowing_settings import create_default_accounts
from borrowing.ledger import get_position
from borrowing.tasks import daily

COMPANY = "_Test Borrowing Co"


class TestBorrowingAgreement(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_company()
		create_default_accounts(COMPANY)
		cls.bank = frappe.db.get_value(
			"Account", {"company": COMPANY, "account_name": "_Test Borrowing Bank"}
		)
		cls.accounts = frappe.get_doc("Borrowing Settings").company_accounts[-1]
		# The first of a month, far enough back for several instalments to have fallen due.
		cls.start = getdate(add_months(get_first_day(today()), -4))
		make_fiscal_year(cls.start)

	def make_agreement(self, receive=True, **values):
		agreement = frappe.new_doc("Borrowing Agreement")
		agreement.update(
			{
				"company": COMPANY,
				"lender_type": "Supplier",
				"lender": "_Test Borrowing Lender",
				"agreement_date": self.start,
				"expected_receipt_date": self.start,
				"principal_amount": 120_000_000,
				"interest_rate": 15,
				"day_count_basis": "30/360",
				"number_of_instalments": 12,
				"bank_account": self.bank,
				**values,
			}
		)
		agreement.insert()
		agreement.submit()
		if receive:
			self.receive(agreement)
		return agreement

	def receive(self, agreement, **values):
		receipt = make_receipt(agreement.name)
		receipt.update({"posting_date": self.start, "bank_account": self.bank, **values})
		receipt.insert()
		receipt.submit()
		agreement.reload()
		return receipt

	def repay(self, agreement, posting_date, amount, **values):
		repayment = make_repayment(agreement.name)
		repayment.update(
			{"posting_date": posting_date, "amount": amount, "bank_account": self.bank, **values}
		)
		repayment.insert()
		repayment.submit()
		agreement.reload()
		return repayment

	def balance(self, account):
		return flt(
			frappe.db.get_value("GL Entry", {"account": account, "is_cancelled": 0}, [{"SUM": "debit"}])
		) - flt(frappe.db.get_value("GL Entry", {"account": account, "is_cancelled": 0}, [{"SUM": "credit"}]))

	def lines(self, doc):
		return {
			row.account: (row.debit, row.credit)
			for row in frappe.get_doc("Journal Entry", doc.journal_entry).accounts
		}

	def test_receipt_posts_principal_and_fee(self):
		agreement = self.make_agreement(receive=False)
		self.assertEqual(agreement.status, "Awaiting Funds")
		receipt = self.receive(agreement, fee_amount=1_200_000)
		self.assertEqual(
			self.lines(receipt),
			{
				self.bank: (118_800_000, 0),
				self.accounts.fee_account: (1_200_000, 0),
				self.accounts.principal_account: (0, 120_000_000),
			},
		)
		self.assertIn(agreement.status, ("Active", "Overdue"))
		self.assertEqual(agreement.principal_outstanding, 120_000_000)
		with self.assertRaises(frappe.ValidationError):
			self.receive(agreement)

	def test_schedule_follows_actual_receipt_date(self):
		agreement = self.make_agreement(receive=False)
		late = add_days(self.start, 9)
		self.receive(agreement, posting_date=late)
		self.assertEqual(getdate(agreement.repayment_schedule[0].due_date), getdate(add_months(late, 1)))
		self.assertEqual(len(agreement.repayment_schedule), 12)
		self.assertEqual({r.docstatus for r in agreement.repayment_schedule}, {1})

	def test_instalment_on_due_date(self):
		before = self.balance(self.accounts.interest_expense_account)
		agreement = self.make_agreement(withholding_tax_rate=10)
		due = agreement.repayment_schedule[0]
		self.assertEqual(due.total_amount, 11_500_000)
		repayment = self.repay(agreement, due.due_date, due.total_amount)

		self.assertEqual((repayment.principal_paid, repayment.interest_paid), (10_000_000, 1_500_000))
		self.assertEqual(
			self.lines(repayment),
			{
				self.accounts.principal_account: (10_000_000, 0),
				self.accounts.interest_payable_account: (1_500_000, 0),
				self.accounts.withholding_tax_account: (0, 150_000),
				self.bank: (0, 11_350_000),
			},
		)
		self.assertEqual(agreement.repayment_schedule[0].status, "Paid")
		self.assertEqual(agreement.repayment_schedule[1].interest_amount, 1_375_000)
		self.assertEqual(agreement.principal_outstanding, 110_000_000)
		self.assertEqual(agreement.interest_outstanding, 0)
		self.assertEqual(self.balance(self.accounts.interest_expense_account) - before, 1_500_000)

	def test_ledger_agrees_with_agreement(self):
		principal = self.balance(self.accounts.principal_account)
		interest = self.balance(self.accounts.interest_payable_account)
		agreement = self.make_agreement(day_count_basis="Actual/365", interest_rate=13.7)
		self.repay(agreement, add_days(self.start, 40), 7_654_321.09)
		agreement.accrue_interest(str(add_days(self.start, 75)))
		agreement.reload()
		self.assertAlmostEqual(
			principal - self.balance(self.accounts.principal_account), agreement.principal_outstanding, 2
		)
		self.assertAlmostEqual(
			interest - self.balance(self.accounts.interest_payable_account), agreement.interest_outstanding, 2
		)

	def test_accruals_are_split_by_month(self):
		agreement = self.make_agreement(day_count_basis="Actual/365")
		agreement.accrue_interest(str(add_days(add_months(self.start, 2), 5)))
		dates = frappe.get_all(
			"Borrowing Interest Accrual",
			{"borrowing_agreement": agreement.name, "docstatus": 1},
			pluck="to_date",
			order_by="to_date",
		)
		self.assertEqual(
			dates,
			[
				getdate(add_days(add_months(self.start, 1), -1)),
				getdate(add_days(add_months(self.start, 2), -1)),
				getdate(add_days(add_months(self.start, 2), 5)),
			],
		)

	def test_full_early_settlement_closes(self):
		agreement = self.make_agreement()
		day = add_days(self.start, 45)
		repayment = make_repayment(agreement.name)
		repayment.update({"posting_date": day, "bank_account": self.bank, "amount": 1})
		repayment.insert()
		self.repay(agreement, day, repayment.payoff_amount)
		self.assertEqual(agreement.status, "Closed")
		self.assertEqual(agreement.total_outstanding, 0)
		self.assertEqual({r.status for r in agreement.repayment_schedule}, {"Paid"})

	def test_penalty_and_overpayment(self):
		agreement = self.make_agreement()
		day = add_months(self.start, 1)
		repayment = self.repay(agreement, day, 11_600_000, penalty_amount=100_000)
		self.assertEqual(repayment.principal_paid, 10_000_000)
		self.assertEqual(self.lines(repayment)[self.accounts.penalty_account], (100_000, 0))
		with self.assertRaises(frappe.ValidationError):
			self.repay(agreement, day, 200_000_000)

	def test_order_of_entries_is_protected(self):
		agreement = self.make_agreement()
		first = self.repay(agreement, add_months(self.start, 1), 11_500_000)
		second = self.repay(agreement, add_months(self.start, 2), 5_000_000)
		with self.assertRaises(frappe.ValidationError):
			self.repay(agreement, add_days(self.start, 3), 1000)
		first.reload()
		self.assertRaises(frappe.ValidationError, first.cancel)
		second.reload()
		second.cancel()
		agreement.reload()
		self.assertEqual(agreement.principal_outstanding, 110_000_000)
		self.assertEqual(agreement.interest_outstanding, 1_375_000)
		self.assertEqual(frappe.db.get_value("Journal Entry", second.journal_entry, "docstatus"), 2)

	def test_unwinding_everything(self):
		agreement = self.make_agreement()
		receipt = frappe.get_last_doc("Borrowing Receipt", {"borrowing_agreement": agreement.name})
		agreement.accrue_interest(str(add_days(self.start, 20)))
		self.assertRaises(frappe.ValidationError, receipt.cancel)
		accrual = frappe.get_last_doc("Borrowing Interest Accrual", {"borrowing_agreement": agreement.name})
		accrual.cancel()
		receipt.reload()
		receipt.cancel()
		agreement.reload()
		self.assertEqual(agreement.status, "Awaiting Funds")
		self.assertEqual(agreement.total_outstanding, 0)
		agreement.cancel()
		self.assertEqual(frappe.db.get_value("Borrowing Agreement", agreement.name, "status"), "Cancelled")

	def test_journal_entry_cannot_be_cancelled_alone(self):
		agreement = self.make_agreement()
		receipt = frappe.get_last_doc("Borrowing Receipt", {"borrowing_agreement": agreement.name})
		entry = frappe.get_doc("Journal Entry", receipt.journal_entry)
		self.assertRaises(frappe.LinkExistsError, entry.cancel)

	def test_accounts_user_can_post_but_not_cancel(self):
		user = "borrowing-user@example.com"
		if not frappe.db.exists("User", user):
			doc = frappe.new_doc("User")
			doc.update({"email": user, "first_name": "Borrowing User", "send_welcome_email": 0})
			doc.insert()
			doc.add_roles("Accounts User")
		with self.set_user(user):
			agreement = self.make_agreement()
			repayment = self.repay(agreement, add_months(self.start, 1), 11_500_000)
			self.assertRaises(frappe.PermissionError, repayment.cancel)

	def test_reports(self):
		from frappe.desk.query_report import run

		agreement = self.make_agreement()
		self.repay(agreement, add_months(self.start, 1), 11_500_000)
		base = {"company": COMPANY}
		rows = run("Borrowing Outstanding", base)["result"]
		row = next(r for r in rows if isinstance(r, dict) and r.get("agreement") == agreement.name)
		self.assertEqual((row["principal_outstanding"], row["current"]), (110_000_000, 110_000_000))

		rows = run("Borrowing Repayments Due", {**base, "to_date": add_months(self.start, 3)})["result"]
		rows = [r for r in rows if isinstance(r, dict) and r.get("agreement") == agreement.name]
		self.assertEqual(len(rows), 2)
		self.assertEqual(rows[0]["principal_due"], 10_000_000)
		self.assertEqual(rows[0]["interest_due"], 1_375_000)

		rows = run("Borrowing Interest Expense", {**base, "from_date": self.start, "to_date": today()})[
			"result"
		]
		row = next(r for r in rows if isinstance(r, dict) and r.get("agreement") == agreement.name)
		self.assertEqual(row["total"], 1_500_000)

	def test_daily_job_accrues_to_last_month_end(self):
		agreement = self.make_agreement()
		with (
			self.change_settings("Borrowing Settings", automatic_interest_accrual=1),
			self.patch_commits(),
		):
			daily()
		agreement.reload()
		self.assertEqual(getdate(agreement.last_accrual_date), getdate(add_days(get_first_day(today()), -1)))
		self.assertEqual(agreement.status, "Overdue")
		self.assertEqual(get_position(agreement).interest_outstanding, agreement.interest_outstanding)

	def patch_commits(self):
		from unittest.mock import patch

		return patch.object(frappe.db, "commit", lambda *args, **kwargs: None)

	def test_navigation_is_installed(self):
		self.assertTrue(frappe.db.get_value("Sidebar", "Borrowing", "standard"))
		self.assertTrue(frappe.db.get_value("Dock", "borrowing", "standard"))
		for item in frappe.get_doc("Sidebar", "Borrowing").items:
			if item.link_to:
				self.assertTrue(frappe.db.exists(item.link_doctype, item.link_to), item.link_to)
		self.assertTrue(frappe.db.exists("Workspace", "Borrowing"))


def make_fiscal_year(day):
	"""Early in the year the tests reach back into the previous one, which may have no fiscal year."""
	if frappe.db.exists("Fiscal Year", {"year_start_date": ["<=", day], "year_end_date": [">=", day]}):
		return
	fiscal_year = frappe.new_doc("Fiscal Year")
	fiscal_year.update(
		{
			"year": str(day.year),
			"year_start_date": f"{day.year}-01-01",
			"year_end_date": f"{day.year}-12-31",
		}
	)
	fiscal_year.insert()


def make_company():
	if not frappe.db.exists("Company", COMPANY):
		company = frappe.new_doc("Company")
		company.update(
			{"company_name": COMPANY, "abbr": "_TBC", "default_currency": "TZS", "country": "Tanzania"}
		)
		company.insert()
	if not frappe.db.exists("Account", {"company": COMPANY, "account_name": "_Test Borrowing Bank"}):
		account = frappe.new_doc("Account")
		account.update(
			{
				"company": COMPANY,
				"account_name": "_Test Borrowing Bank",
				"account_type": "Bank",
				"parent_account": frappe.db.get_value(
					"Account", {"company": COMPANY, "account_name": "Bank Accounts", "is_group": 1}
				),
			}
		)
		account.insert()
	if not frappe.db.exists("Supplier", "_Test Borrowing Lender"):
		supplier = frappe.new_doc("Supplier")
		supplier.update({"supplier_name": "_Test Borrowing Lender", "supplier_type": "Company"})
		supplier.insert()
