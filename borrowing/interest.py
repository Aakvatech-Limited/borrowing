# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

"""Interest and schedule arithmetic. Nothing here reads or writes the database.

Interest is always worked out as a running total from the day the funds were received, and an
amount for a period is the difference between two rounded running totals. Accruals and schedule
rows therefore add up to the same figure however the time in between is split.
"""

from datetime import date

from frappe.utils import add_months, flt, getdate

MONTHS_PER_PERIOD = {"Monthly": 1, "Quarterly": 3, "Half-Yearly": 6, "Yearly": 12}
DAYS_IN_YEAR = {"Actual/365": 365, "Actual/360": 360, "30/360": 360}


def day_number(day: date, basis: str) -> int:
	"""Number a day so that the difference between two of them is the days to charge."""
	if basis == "30/360":
		return day.year * 360 + day.month * 30 + min(day.day, 30)
	return day.toordinal()


def cumulative_interest(balance_changes: list, to_date, rate: float, basis: str) -> float:
	"""Interest from the first balance change up to `to_date`, unrounded.

	`balance_changes` holds `(date, amount)` pairs: the funds received, then repayments as
	negative amounts. A change counts from its own date, so the day money arrives is charged and
	the day it is repaid is not.
	"""
	to_date = getdate(to_date)
	changes = sorted(((getdate(day), amount) for day, amount in balance_changes), key=lambda c: c[0])
	balance = total = 0.0
	for index, (day, amount) in enumerate(changes):
		if day >= to_date:
			break
		balance += amount
		until = min(changes[index + 1][0], to_date) if index + 1 < len(changes) else to_date
		total += balance * (day_number(until, basis) - day_number(day, basis))
	return total * flt(rate) / 100 / DAYS_IN_YEAR[basis]


def interest_between(balance_changes, from_date, to_date, rate, basis, precision=2) -> float:
	return flt(
		flt(cumulative_interest(balance_changes, to_date, rate, basis), precision)
		- flt(cumulative_interest(balance_changes, from_date, rate, basis), precision),
		precision,
	)


def build_schedule(
	principal: float,
	rate: float,
	basis: str,
	method: str,
	frequency: str,
	instalments: int,
	start_date,
	first_due_date=None,
	precision: int = 2,
) -> list[dict]:
	months = MONTHS_PER_PERIOD[frequency]
	start_date = getdate(start_date)
	first_due_date = getdate(first_due_date or add_months(start_date, months))
	period_rate = flt(rate) / 100 * months / 12

	if method == "Equal Instalments":
		if period_rate:
			instalment = principal * period_rate / (1 - (1 + period_rate) ** -instalments)
		else:
			instalment = principal / instalments
		instalment = flt(instalment, precision)

	rows = []
	changes = [(start_date, principal)]
	balance = principal
	period_start = start_date
	for number in range(instalments):
		due_date = getdate(add_months(first_due_date, number * months))
		interest = interest_between(changes, period_start, due_date, rate, basis, precision)

		if number == instalments - 1:
			portion = balance
		elif method == "Equal Principal":
			portion = flt(principal / instalments, precision)
		elif method == "Equal Instalments":
			portion = max(flt(instalment - interest, precision), 0)
		else:
			portion = 0
		portion = flt(min(portion, balance), precision)

		rows.append({"due_date": due_date, "principal_amount": portion, "interest_amount": interest})
		changes.append((due_date, -portion))
		balance = flt(balance - portion, precision)
		period_start = due_date
	return rows


def project_interest(
	rows: list, received_date, repayments: list, as_of, rate: float, basis: str, precision: int = 2
) -> list[float]:
	"""Interest for each schedule row, given what has really been repaid up to `as_of`.

	Up to `as_of` the real balance is used, so paying late costs more and paying early costs less.
	After it, repayments are assumed to follow the schedule, with any arrears cleared at `as_of`.
	`repayments` holds `(date, principal repaid)` pairs, none later than `as_of`.
	"""
	received_date, as_of = getdate(received_date), getdate(as_of)
	principal = flt(sum(flt(row["principal_amount"]) for row in rows), precision)
	changes = [(received_date, principal), *((getdate(day), -flt(amount)) for day, amount in repayments)]
	actual = balance = flt(principal - sum(flt(amount) for _day, amount in repayments), precision)

	scheduled = principal
	pending = []
	for row in rows:
		scheduled = flt(scheduled - flt(row["principal_amount"]), precision)
		pending.append((max(getdate(row["due_date"]), as_of), scheduled))
	for day, scheduled_balance in pending:
		target = min(actual, scheduled_balance)
		if target < balance:
			changes.append((day, target - balance))
			balance = target

	result = []
	period_start = received_date
	for index, row in enumerate(rows):
		period_end = getdate(row["due_date"])
		if index == len(rows) - 1:
			period_end = max(period_end, as_of)
		result.append(interest_between(changes, period_start, period_end, rate, basis, precision))
		period_start = period_end
	return result
