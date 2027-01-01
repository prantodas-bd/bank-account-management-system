"""Command-line menu for the banking app."""
from getpass import getpass

from mysql.connector import IntegrityError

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
            print("Admin features come in the next step.")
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
