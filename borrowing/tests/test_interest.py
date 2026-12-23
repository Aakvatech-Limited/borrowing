# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

from itertools import pairwise

from frappe.tests import UnitTestCase
from frappe.utils import getdate

from borrowing.interest import build_schedule, interest_between, project_interest


class TestInterest(UnitTestCase):
	def test_equal_principal_on_30_360(self):
		rows = build_schedule(120_000_000, 15, "30/360", "Equal Principal", "Monthly", 12, "2026-01-01")
		self.assertEqual(rows[0]["due_date"], getdate("2026-02-01"))
		self.assertEqual((rows[0]["principal_amount"], rows[0]["interest_amount"]), (10_000_000, 1_500_000))
		self.assertEqual(rows[1]["interest_amount"], 1_375_000)
		self.assertEqual(sum(r["principal_amount"] for r in rows), 120_000_000)

	def test_equal_instalments_are_level(self):
		rows = build_schedule(1_000_000, 12, "30/360", "Equal Instalments", "Monthly", 12, "2026-01-01")
		totals = {round(r["principal_amount"] + r["interest_amount"], 2) for r in rows[:-1]}
		self.assertEqual(totals, {88_848.79})
		self.assertAlmostEqual(sum(r["principal_amount"] for r in rows), 1_000_000, places=2)
		self.assertAlmostEqual(
			rows[-1]["principal_amount"] + rows[-1]["interest_amount"], 88_848.79, delta=0.1
		)

	def test_principal_at_maturity(self):
		rows = build_schedule(
			1_000_000, 10, "Actual/365", "Principal at Maturity", "Quarterly", 4, "2026-01-01"
		)
		self.assertEqual([r["principal_amount"] for r in rows], [0, 0, 0, 1_000_000])
		self.assertAlmostEqual(sum(r["interest_amount"] for r in rows), 100_000, places=2)

	def test_actual_365_counts_days(self):
		changes = [(getdate("2026-01-01"), 100_000_000)]
		self.assertEqual(interest_between(changes, "2026-01-01", "2026-01-31", 12, "Actual/365"), 986_301.37)

	def test_split_periods_add_up(self):
		changes = [("2026-01-01", 777_777.77), ("2026-02-10", -33_333.33)]
		args = (13.37, "Actual/360")
		whole = interest_between(changes, "2026-01-01", "2026-06-30", *args)
		days = ["2026-01-01", "2026-01-17", "2026-02-09", "2026-02-28", "2026-05-05", "2026-06-30"]
		parts = sum(interest_between(changes, a, b, *args) for a, b in pairwise(days))
		self.assertAlmostEqual(whole, parts, places=2)

	def test_projection_matches_schedule_when_paid_on_time(self):
		rows = build_schedule(900_000, 18, "Actual/365", "Equal Principal", "Monthly", 9, "2026-01-15")
		paid = [(r["due_date"], r["principal_amount"]) for r in rows[:3]]
		projected = project_interest(rows, "2026-01-15", paid, rows[2]["due_date"], 18, "Actual/365")
		self.assertEqual(projected, [r["interest_amount"] for r in rows])

	def test_projection_after_early_and_late_payment(self):
		rows = build_schedule(100_000, 12, "30/360", "Principal at Maturity", "Monthly", 3, "2026-01-01")
		early = project_interest(rows, "2026-01-01", [("2026-02-01", 50_000)], "2026-02-01", 12, "30/360")
		self.assertEqual(early, [1000, 500, 500])
		late = project_interest(rows, "2026-01-01", [], "2026-05-01", 12, "30/360")
		self.assertEqual(late, [1000, 1000, 2000])
