"""Command-line menu for registration and login."""
from getpass import getpass

from mysql.connector import IntegrityError

import auth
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
    else:
        print(auth.LOGIN_FAILED)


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
