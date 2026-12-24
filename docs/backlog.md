# Borrowing backlog

Everything still to be done on the app, in one place.

**Status:** `To do`, `In progress`, `Blocked`, `Done`, `Dropped`
**Priority:** `P1` before live use, `P2` next, `P3` later

How to use it:

- Take the highest-priority item that is not blocked, and set it to `In progress`.
- Change the status in the same commit or pull request as the work, and put the ID in the commit message, for example `feat: multiple drawdowns (BOR-10)`.
- Move finished items to [Done](#done) with the date. Never reuse an ID.
- Priorities are a first proposal. Change them once the open decisions are answered.

## Decisions needed

These change what gets built, so they come first.

| ID | Question | Affects | Answer |
|---|---|---|---|
| D-1 | Do real loans arrive in several drawdowns, in foreign currency, or both? | BOR-10, BOR-11 | |
| D-2 | Are any rates floating, such as a base rate plus a margin? | BOR-12 | |
| D-3 | Does the auditor require fees to be spread over the loan's life (IFRS 9)? | BOR-20 | |
| D-4 | Which withholding tax rates apply to which lenders, and is tax due on payment or on accrual? | BOR-21 | |
| D-5 | After an early principal payment, do lenders shorten the loan or lower the instalments? | BOR-14 | |
| D-6 | Which existing loans must be loaded at go-live, and as of what date? | BOR-03 | |
| D-7 | Are GPLv3 and "Aakvatech, info@aakvatech.com" right for licence and publisher? | BOR-40 | |

## P1: before live use

| ID | Item | Done when | Status |
|---|---|---|---|
| BOR-01 | Add the CI workflow files (`.github/workflows/ci.yml`, `linter.yml`) | Tests run on GitHub and pass. The files are written, but the push was refused, so someone with workflow permission must add them. | Blocked |
| BOR-02 | Accountant reviews the postings on a test site | Receipt, accrual, repayment, penalty, withholding tax and cancellation entries are signed off | To do |
| BOR-03 | Opening balances for loans already running | A loan can start part-way through, with its outstanding principal, unpaid interest and remaining schedule, without posting the original receipt again | To do |
| BOR-04 | Compare schedules with real lender schedules | At least one real loan per lender matches to the cent, or the difference is explained. Include month-end dates on 30/360, where a short February is charged as fewer than 30 days. | To do |
| BOR-05 | Closed and frozen periods | Tests show that accruals and repayments in a closed period fail cleanly, and that the daily job logs the failure and carries on with other loans | To do |
| BOR-06 | Failed accruals are noticed | Accounts Managers are told when the daily job fails for a loan. Today it only writes an Error Log. | To do |
| BOR-07 | Bank reconciliation | Receipts and repayments can be matched to bank statement lines in ERPNext's reconciliation tools, with a test | To do |

## P2: loan features

| ID | Item | Done when | Status |
|---|---|---|---|
| BOR-10 | Multiple drawdowns | Several receipts against one agreement up to the limit, interest charged on each from its own date, undrawn amount shown | To do |
| BOR-11 | Foreign-currency borrowing | Loan currency can differ from company currency, with exchange gain or loss on repayment and period-end revaluation | To do |
| BOR-12 | Floating and changed interest rates | Dated rates on an agreement, used by accruals and the remaining schedule | To do |
| BOR-13 | Restructuring | Change the tenure, rate or instalments of a running loan, keep the old terms on record, and optionally add unpaid interest to principal | To do |
| BOR-14 | Early principal payments | Choose to lower later instalments or shorten the loan. Today the earliest unpaid principal is reduced. Depends on D-5. | To do |
| BOR-15 | Grace periods | Interest-only or no-payment periods at the start, with optional capitalising of interest | To do |
| BOR-16 | Penalties and early-settlement fees | Late penalty suggested from a rate and grace days, and an early-settlement fee. Today a penalty is typed in by hand. | To do |
| BOR-17 | Due dates on weekends and holidays | Due dates move by a chosen rule using a Holiday List | To do |
| BOR-18 | Custom schedules | Type or import irregular instalments when the lender's schedule fits none of the methods | To do |

## P2: accounting and tax

| ID | Item | Done when | Status |
|---|---|---|---|
| BOR-20 | Spread fees over the loan's life | Effective interest method, IFRS 9. Today fees are expensed when the funds arrive. Depends on D-3. | To do |
| BOR-21 | ERPNext withholding tax | Uses Tax Withholding Category and appears in its reports. Today it is a rate on the agreement. Depends on D-4. | To do |
| BOR-22 | Match entries in Accounts Payable | Repayments settle the receipt and accrual entries they pay. Today only the lender's net balance is right in that report. | To do |
| BOR-23 | Current and non-current split in the ledger | Period-end entry moves principal due within 12 months to a current account. Today the split is only in a report. | To do |
| BOR-24 | Capitalised borrowing costs | Interest can go to an asset under construction instead of expense (IAS 23) | To do |
| BOR-25 | Accounting dimensions | Project and custom dimensions carried to the Journal Entries. Today only the cost center is. | To do |

## P2: reports and alerts

| ID | Item | Done when | Status |
|---|---|---|---|
| BOR-30 | Outstanding as on any date | Balances can be shown for a past date. Today the report shows current balances only. | To do |
| BOR-31 | Reminders before instalments fall due | Email or notification a set number of days ahead, and when overdue | To do |
| BOR-32 | Lender statement | Opening balance, receipts, interest, payments and closing balance for a period, with a print format | To do |
| BOR-33 | Ledger check report | Compares each agreement's balances with the General Ledger and lists differences | To do |
| BOR-34 | Funding gap report | Frappe Lending collections due against borrowing repayments due, by month, plus the margin between interest earned and paid. Must work when Lending is not installed. | To do |
| BOR-35 | Print formats | Agreement summary, repayment schedule and payment advice | To do |

## P2: release and quality

| ID | Item | Done when | Status |
|---|---|---|---|
| BOR-40 | Confirm licence and publisher | D-7 is answered, and any change is made in `hooks.py`, `pyproject.toml`, `license.txt` and `README.md` | To do |
| BOR-41 | Branches and releases | `version-16` branch, protection rules and tagged releases agreed and set up | To do |
| BOR-42 | Test two users posting at once | Two repayments submitted together on one loan cannot both use the same balance | To do |
| BOR-43 | Test across year end | Tests also pass when run in January to April | To do |
| BOR-44 | Test restricted users | User Permissions on company and lender hold in forms, reports, number cards and server methods | To do |
| BOR-45 | Test at volume | Daily job and reports timed with 1,000 agreements | To do |
| BOR-46 | User guide | Step-by-step guide with screenshots in `docs/` | To do |

## P3: later

| ID | Item | Done when | Status |
|---|---|---|---|
| BOR-50 | Overdrafts and revolving credit | Draw and repay repeatedly up to a limit, with interest on the daily balance | To do |
| BOR-51 | Trust receipts | Short-term import finance linked to a purchase invoice, with a facility limit | To do |
| BOR-52 | Security and guarantees | Record what is pledged for each loan, its value and release | To do |
| BOR-53 | Covenants and document expiry | Record loan conditions and warn before review or expiry dates | To do |
| BOR-54 | Many small lenders or depositors | Bulk agreements, rollovers and early withdrawals. Check licensing before taking deposits from the public. | To do |
| BOR-55 | Payment approval and bank files | Workflow for repayments, and export of bank payment files | To do |
| BOR-56 | Swahili translation | Labels and messages translated | To do |
| BOR-57 | Frappe Marketplace listing | App name checked, listing text and screenshots ready | To do |

## Done

| ID | Item | Date |
|---|---|---|
| BOR-90 | App structure for Frappe and ERPNext version 16 | 2026-12-23 |
| BOR-91 | Borrowing Agreement with three repayment methods and three day-count bases | 2026-12-23 |
| BOR-92 | Borrowing Receipt, with fees deducted by the lender | 2026-12-23 |
| BOR-93 | Interest accrual, on demand and at month end | 2026-12-23 |
| BOR-94 | Borrowing Repayment, with penalty, interest and principal split and withholding tax | 2026-12-23 |
| BOR-95 | Reports: Outstanding, Repayments Due, Interest Expense | 2026-12-23 |
| BOR-96 | Version 16 navigation: app icon, dock, sidebar, home page and number cards | 2026-12-23 |
| BOR-97 | Settings with default accounts for each company | 2026-12-23 |
