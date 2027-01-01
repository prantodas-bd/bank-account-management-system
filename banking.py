"""Account and money rules. Functions here never commit; run() does."""
import re
import secrets
from decimal import Decimal

from mysql.connector import Error, IntegrityError

import auth
from db import get_connection

LIMIT = Decimal("50000")  # per withdrawal or transfer
MAX_BALANCE = Decimal("9999999999999.99")  # largest DECIMAL(15,2)
RETRY_ERRORS = (1205, 1213)  # lock wait timeout, deadlock


class BankError(Exception):
    """A rule was broken; the message is safe to show the user."""


def parse_amount(text):
    text = text.strip()
    if not re.fullmatch(r"[0-9]{1,13}(\.[0-9]{1,2})?", text):
        raise BankError("Enter an amount such as 500 or 500.50.")
    amount = Decimal(text)
    if amount <= 0:
        raise BankError("Amount must be greater than zero.")
    return amount


def check_limit(amount):
    if amount > LIMIT:
        raise BankError("The limit is 50,000 per withdrawal or transfer.")


def require_active(cursor, user):
    """Refuse a session whose login has been locked since it started."""
    # FOR SHARE: an admin's lock and this action must take turns.
    cursor.execute("SELECT status FROM users WHERE user_id = %s FOR SHARE",
                   (user["user_id"],))
    row = cursor.fetchone()
    if row is None or row["status"] != "active":
        raise BankError("Your login is locked. Contact an admin.")


def open_account(conn, user, account_type):
    if account_type not in ("savings", "current"):
        raise BankError("Choose savings or current.")
    cursor = conn.cursor(dictionary=True)
    require_active(cursor, user)
    for _ in range(5):
        number = str(secrets.randbelow(9_000_000_000) + 1_000_000_000)
        try:
            cursor.execute(
                "INSERT INTO accounts (account_number, customer_id, "
                "account_type) VALUES (%s, %s, %s)",
                (number, user["customer_id"], account_type))
        except IntegrityError:
            continue  # number already used: try another
        auth.log(cursor, user["user_id"], "open_account", True, number)
        return number
    raise BankError("Could not open an account. Try again.")


def list_accounts(conn, user):
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT account_id, account_number, account_type, status, balance "
        "FROM accounts WHERE customer_id = %s ORDER BY account_id",
        (user["customer_id"],))
    return cursor.fetchall()


def find_id(cursor, number):
    cursor.execute(
        "SELECT account_id FROM accounts WHERE account_number = %s", (number,))
    row = cursor.fetchone()
    return row["account_id"] if row else None


def lock(cursor, account_id):
    cursor.execute(
        "SELECT account_id, customer_id, status, balance FROM accounts "
        "WHERE account_id = %s FOR UPDATE", (account_id,))
    return cursor.fetchone()


def check_owner(account, user):
    if account is None or account["customer_id"] != user["customer_id"]:
        raise BankError("Account not found.")
    if account["status"] != "active":
        raise BankError("This account is not active.")


def change_balance(cursor, account_id, change):
    cursor.execute(
        "UPDATE accounts SET balance = balance + %s WHERE account_id = %s",
        (change, account_id))


def record(cursor, user, kind, source, destination, amount):
    """Write the transaction, its ledger lines and the activity log."""
    cursor.execute(
        "INSERT INTO transactions (type, source_account_id, "
        "destination_account_id, amount, created_by) "
        "VALUES (%s, %s, %s, %s, %s)",
        (kind, source, destination, amount, user["user_id"]))
    transaction_id = cursor.lastrowid
    for account_id, entry in ((source, "debit"), (destination, "credit")):
        if account_id is not None:
            cursor.execute(
                "INSERT INTO ledger_entries (transaction_id, account_id, "
                "entry_type, amount) VALUES (%s, %s, %s, %s)",
                (transaction_id, account_id, entry, amount))
    auth.log(cursor, user["user_id"], kind, True)


def deposit(conn, user, number, amount):
    cursor = conn.cursor(dictionary=True)
    require_active(cursor, user)
    account = lock(cursor, find_id(cursor, number))
    check_owner(account, user)
    if account["balance"] + amount > MAX_BALANCE:
        raise BankError("This deposit is too large.")
    change_balance(cursor, account["account_id"], amount)
    record(cursor, user, "deposit", None, account["account_id"], amount)
    return account["balance"] + amount


def withdraw(conn, user, number, amount):
    check_limit(amount)
    cursor = conn.cursor(dictionary=True)
    require_active(cursor, user)
    account = lock(cursor, find_id(cursor, number))  # lock first
    check_owner(account, user)
    if account["balance"] < amount:                  # then check
        raise BankError("Not enough funds.")
    change_balance(cursor, account["account_id"], -amount)
    record(cursor, user, "withdrawal", account["account_id"], None, amount)
    return account["balance"] - amount


def transfer(conn, user, number, to_number, amount):
    check_limit(amount)
    cursor = conn.cursor(dictionary=True)
    require_active(cursor, user)
    source_id = find_id(cursor, number)
    target_id = find_id(cursor, to_number)
    if source_id is None:
        raise BankError("Account not found.")
    if target_id is None:
        raise BankError("Destination account not found or not active.")
    if source_id == target_id:
        raise BankError("Choose a different destination account.")
    # Always lock the lower ID first, to avoid deadlocks.
    rows = {i: lock(cursor, i) for i in sorted((source_id, target_id))}
    source, target = rows[source_id], rows[target_id]
    check_owner(source, user)
    if target["status"] != "active":
        raise BankError("Destination account not found or not active.")
    if source["balance"] < amount:
        raise BankError("Not enough funds.")
    if target["balance"] + amount > MAX_BALANCE:
        raise BankError("This transfer is too large.")
    change_balance(cursor, source_id, -amount)
    change_balance(cursor, target_id, amount)
    record(cursor, user, "transfer", source_id, target_id, amount)
    return source["balance"] - amount


def history(conn, user, number):
    """Latest 10 transactions of one of the user's accounts."""
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT account_id FROM accounts "
        "WHERE account_number = %s AND customer_id = %s",
        (number, user["customer_id"]))
    account = cursor.fetchone()
    if account is None:
        raise BankError("Account not found.")
    account_id = account["account_id"]
    cursor.execute(
        "SELECT created_at, type, amount, "
        "IF(destination_account_id = %s, 'in', 'out') AS direction "
        "FROM transactions WHERE source_account_id = %s "
        "OR destination_account_id = %s "
        "ORDER BY transaction_id DESC LIMIT 10",
        (account_id, account_id, account_id))
    return cursor.fetchall()


def log_failure(user, action, reason):
    # A new connection, because the failed work was rolled back.
    with get_connection() as conn:
        auth.log(conn.cursor(), user["user_id"], action, False, reason[:255])
        conn.commit()


def run(user, action, work, *args):
    """Run one money action as a single database transaction."""
    for attempt in range(1, 4):
        committing = False
        try:
            with get_connection() as conn:
                result = work(conn, user, *args)
                committing = True
                conn.commit()
            return result
        except BankError as error:
            log_failure(user, action, str(error))
            raise
        except Error as error:
            if error.errno in RETRY_ERRORS and attempt < 3:
                continue
            if committing:
                raise BankError("Result uncertain. Check your balance and "
                                "history before trying again.") from error
            raise BankError("Database error. Nothing was saved.") from error
