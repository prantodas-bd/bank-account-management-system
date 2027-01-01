"""Command-line menu for the banking app."""
from getpass import getpass

from mysql.connector import IntegrityError

import admin
import auth
import banking
from db import get_connection


def register():
    full_name = input("Full name: ")
    email = input("Email: ")
    phone = input("Phone: ")
    username = input("Username: ")
    password = getpass("Password (hidden): ")
    if password != getpass("Repeat password: "):
        print("Passwords do not match.")
        return
    try:
        with get_connection() as conn:
            auth.register_customer(
                conn, full_name, email, phone, username, password)
            conn.commit()
        print("Registration successful. You can now log in.")
    except ValueError as error:
        print(error)
        log_failed_registration("invalid input")
    except IntegrityError:
        print("That username, email or phone cannot be used.")
        log_failed_registration("duplicate details")


def log_failed_registration(reason):
    # A new connection: the failed registration has already been rolled back.
    with get_connection() as conn:
        auth.log(conn.cursor(), None, "register", False, reason)
        conn.commit()


def log_in():
    username = input("Username: ")
    password = getpass("Password (hidden): ")
    with get_connection() as conn:
        user = auth.login(conn, username, password)
        conn.commit()
    if user:
        print(f"Welcome, {user['username']} ({user['role']}).")
        if user["role"] == "customer":
            customer_menu(user)
        else:
            admin_menu(user)
    else:
        print(auth.LOGIN_FAILED)


def show_accounts(user):
    with get_connection() as conn:
        accounts = banking.list_accounts(conn, user)
    if not accounts:
        print("You have no accounts yet.")
    for index, account in enumerate(accounts, 1):
        print(f"{index}. {account['account_number']}  "
              f"{account['account_type']}  {account['status']}  "
              f"balance {account['balance']:,.2f}")
    return accounts


def choose_account(user):
    accounts = show_accounts(user)
    if not accounts:
        return None
    choice = input("Choose account (type 1, 2, ... from the list): ").strip()
    for index, account in enumerate(accounts, 1):
        if choice == str(index):
            return account["account_number"]
    print("No such choice.")
    return None


def open_account(user):
    account_type = input("Type (savings/current): ").strip().lower()
    number = banking.run(
        user, "open_account", banking.open_account, account_type)
    print(f"Account opened. Number: {number}")


def move_money(user, kind):
    number = choose_account(user)
    if number is None:
        return
    args = [number]
    if kind == "transfer":
        args.append(input("Destination account number: ").strip())
    try:
        args.append(banking.parse_amount(input("Amount: ")))
    except banking.BankError as error:
        banking.log_failure(user, kind, str(error))
        raise
    actions = {"deposit": banking.deposit, "withdrawal": banking.withdraw,
               "transfer": banking.transfer}
    balance = banking.run(user, kind, actions[kind], *args)
    print(f"Done. New balance: {balance:,.2f}")


def show_history(user):
    number = choose_account(user)
    if number is None:
        return
    with get_connection() as conn:
        rows = banking.history(conn, user, number)
    if not rows:
        print("No transactions yet.")
    for row in rows:
        print(f"{row['created_at']:%Y-%m-%d %H:%M}  {row['type']:<10}  "
              f"{row['direction']:<3}  {row['amount']:,.2f}")


def customer_menu(user):
    actions = {
        "1": lambda: open_account(user),
        "2": lambda: show_accounts(user),
        "3": lambda: move_money(user, "deposit"),
        "4": lambda: move_money(user, "withdrawal"),
        "5": lambda: move_money(user, "transfer"),
        "6": lambda: show_history(user),
    }
    while True:
        choice = input(
            "\n1. Open account  2. My accounts  3. Deposit  4. Withdraw\n"
            "5. Transfer  6. History  0. Log out\nChoose: ").strip()
        if choice == "0":
            break
        if choice not in actions:
            print("Choose 0 to 6.")
            continue
        try:
            actions[choice]()
        except banking.BankError as error:
            print(error)


def show_all_accounts(user):
    rows = banking.run(user, "view_accounts", admin.all_accounts)
    if not rows:
        print("There are no accounts.")
    for row in rows:
        print(f"{row['account_number']}  {row['full_name']}  "
              f"{row['account_type']}  {row['status']}  {row['balance']:,.2f}")


def change_account(user, action):
    number = input("Account number: ").strip()
    if action == "close" and input(
            "Closing is permanent. Type YES: ").strip() != "YES":
        print("Cancelled.")
        return
    banking.run(user, action, admin.change_status, number, action)
    print("Done.")


def change_login(user, locked):
    username = input("Customer username: ").strip()
    action = "lock_login" if locked else "unlock_login"
    banking.run(user, action, admin.set_login_lock, username, locked)
    print("Done.")


def show_logs(user):
    for row in banking.run(user, "view_logs", admin.recent_logs):
        result = "ok" if row["success"] else "FAILED"
        print(f"{row['created_at']:%Y-%m-%d %H:%M}  "
              f"{row['username'] or '-'}  {row['action']}  {result}  "
              f"{row['details'] or ''}")


def show_reconciliation(user):
    rows = banking.run(user, "reconcile", admin.reconcile)
    if not rows:
        print("All balances match the ledger.")
    for row in rows:
        print(f"MISMATCH {row['account_number']}: stored "
              f"{row['balance']:,.2f}, ledger {row['ledger_total']:,.2f}")


def admin_menu(user):
    actions = {
        "1": lambda: show_all_accounts(user),
        "2": lambda: change_account(user, "freeze"),
        "3": lambda: change_account(user, "unfreeze"),
        "4": lambda: change_account(user, "close"),
        "5": lambda: change_login(user, True),
        "6": lambda: change_login(user, False),
        "7": lambda: show_logs(user),
        "8": lambda: show_reconciliation(user),
    }
    while True:
        choice = input(
            "\n1. All accounts  2. Freeze  3. Unfreeze  4. Close\n"
            "5. Lock login  6. Unlock login  7. Logs  8. Reconcile  "
            "0. Log out\nChoose: ").strip()
        if choice == "0":
            break
        if choice not in actions:
            print("Choose 0 to 8.")
            continue
        try:
            actions[choice]()
        except banking.BankError as error:
            print(error)


def main():
    actions = {"1": register, "2": log_in}
    while True:
        choice = input("\n1. Register  2. Log in  0. Exit\nChoose: ").strip()
        if choice == "0":
            break
        if choice in actions:
            actions[choice]()
        else:
            print("Choose 1, 2 or 0.")


if __name__ == "__main__":
    main()
