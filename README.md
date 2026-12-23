# Borrowing

Manage the money your company borrows, in ERPNext: principal, interest accrual, repayments and what is still payable. It is the counterpart of [Frappe Lending](https://github.com/frappe/lending), which covers the money you lend out.

Requires Frappe and ERPNext version 16. The desk navigation uses the `Sidebar` and `Dock` records, so Frappe must be 16.60 or later.

## Installation

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app https://github.com/Aakvatech-Limited/borrowing --branch version-16-hotfix
bench --site your-site install-app borrowing
```

## Getting started

1. Open **Borrowing > Settings** and click **Create Default Accounts** for your company, or choose your own accounts.
2. Create a **Borrowing Agreement** with the lender, amount, rate, day count and repayment method. Submit it.
3. When the money arrives, click **Receive Funds**. The schedule is recalculated from the actual date.
4. When you pay, click **Make Repayment**.

Interest up to each month end is posted by a daily job. Turn this off in Settings to post it yourself with **Accrue Interest**.

## What is posted

Each document submits a Journal Entry, with the lender as party on the payable lines.

| Document | Debit | Credit |
|---|---|---|
| Borrowing Receipt | Bank, Borrowing Fees | Principal Payable |
| Borrowing Interest Accrual | Interest on Borrowings | Interest Payable |
| Borrowing Repayment | Principal Payable, Interest Payable, Penalties | Bank, Withholding Tax Payable |

## Rules worth knowing

- A payment settles penalty first, then interest up to the payment date, then principal.
- Interest is charged on the real balance: paying late costs more, paying early costs less, and the remaining schedule is updated to match.
- An early principal payment reduces the earliest unpaid principal. Later instalments are not re-levelled.
- Entries are made in date order. To record an earlier payment, cancel the later entries first.
- Accounts User can create and submit. Only Accounts Manager can cancel.

## Not covered yet

- Borrowing in a foreign currency, or in more than one drawdown
- Changing rates (floating interest) and restructuring an agreement
- Spreading fees over the life of the loan (effective interest method, IFRS 9). Fees are expensed when the funds arrive.
- Matching repayments to receipts in the standard Accounts Payable report. The lender's net balance is right there, but use **Borrowing Outstanding** and **Borrowing Repayments Due** for detail.

## Development

```bash
bench --site your-test-site set-config allow_tests true
bench --site your-test-site run-tests --app borrowing
```

Code is formatted with [pre-commit](https://pre-commit.com): run `pre-commit install` in this folder.

## License

GNU General Public License v3. See `license.txt`.
