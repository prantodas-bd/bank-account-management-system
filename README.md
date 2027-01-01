# Bank Account Management System

A command-line banking demo where customers can manage accounts, deposit, withdraw, transfer money and review recent transactions. Admins can manage account status, review activity logs and check balances against the ledger.

It is built with Python and MySQL, using bcrypt for password hashing and database transactions to keep money operations consistent. Each money operation updates the balance and records the ledger entries in one transaction, so a failure does not leave money half-moved.

This is a learning project. No real money is involved.

## Features

**Customers**
- Register and log in
- Open savings or current accounts
- Deposit (simulated), withdraw and transfer money
- View balances and the latest 10 transactions of an account

**Admins**
- View all accounts
- Freeze, unfreeze or close accounts (closing is permanent and needs a zero balance)
- Lock or unlock customer logins
- View the latest 20 activity logs
- Reconcile stored balances against the ledger

## What it looks like

Customer menu:

```
1. Open account  2. My accounts  3. Deposit  4. Withdraw
5. Transfer  6. History  0. Log out
Choose: 4
1. 1000000001  savings  active  balance 1,000.00
Choose account (type 1, 2, ... from the list): 1
Amount: 2000
Not enough funds.
```

Admin menu:

```
1. All accounts  2. Freeze  3. Unfreeze  4. Close
5. Lock login  6. Unlock login  7. Logs  8. Reconcile  0. Log out
Choose: 8
All balances match the ledger.
```

## Security and design decisions

- **Passwords** are stored only as salted bcrypt hashes.
- **Parameterised queries** keep user input separate from SQL.
- **Row locks** (`SELECT ... FOR UPDATE`) stop two requests spending the same money.
- **Deadlocks:** transfers lock the lower account ID first, and retry if MySQL still reports one.
- **Money** uses `Decimal` and `DECIMAL(15,2)`, never floating point.
- **Least privilege:** the app connects as `bank_app`, not `root`. It cannot delete rows, and cannot change transaction, ledger or log history.
- **Login lockout:** 5 wrong passwords in a row lock login for 15 minutes.
- **Checks in the database** reject negative balances and invalid transactions.
- **Limit:** 50,000 per withdrawal or transfer.

## Database tables

| Table | Purpose |
|---|---|
| `customers` | Personal details |
| `users` | Logins, password hashes and roles |
| `accounts` | Owner, type, status and balance |
| `transactions` | One row per completed money action |
| `ledger_entries` | Debit and credit lines |
| `activity_logs` | Who did what, including failures |

A transfer creates a debit and a credit. A deposit or withdrawal creates one entry, which is a simplification of full double-entry accounting.

## Setup (Windows PowerShell)

You need Python 3.13, Git and MySQL Server (developed on 9.7), with `mysql` on your PATH.

**1. Get the code and install the packages**

```powershell
git clone https://github.com/prantodas-bd/bank-account-management-system.git
cd bank-account-management-system
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**2. Create the database.** Log in as `root` (only for setup):

```powershell
mysql -u root -p
```

At the `mysql>` prompt, choosing your own password:

```
SOURCE sql/schema.sql
SOURCE sql/002_login_lockout.sql
CREATE USER 'bank_app'@'localhost' IDENTIFIED BY 'choose_a_strong_password';
SOURCE sql/grants.sql
exit
```

**3. Add your settings**

```powershell
Copy-Item .env.example .env
notepad .env
```

Replace `change_me` with the `bank_app` password and save. `.env` is ignored by Git.

## Run

```powershell
.\.venv\Scripts\python.exe check_db.py        # test the connection
.\.venv\Scripts\python.exe create_admin.py    # create an admin login
.\.venv\Scripts\python.exe main.py            # start the app
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest test_auth test_banking test_admin
```

The 24 tests use the configured database and roll back their changes. `sql/test_constraints.sql` (run as `root`) and `sql/test_app_user.sql` (run as `bank_app`) check the database rules and permissions; the errors listed in their comments are expected.

## Known limitations

- Command line only
- One owner per account
- No password reset
- Registration reveals that some detail is already in use
- A locked customer cannot move money, but can still view accounts until logging out
- The lockout time is fixed, so someone who knows a username can keep locking it
- The limit is per transaction, not per day
- If the database is unavailable, some screens show a technical error
- Anyone with the app's database password can create an admin

## Future improvements

Password reset, a growing login cooldown, daily limits, joint accounts and a web interface.
