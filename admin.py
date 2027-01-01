"""Admin actions. Run each through banking.run(), which commits and logs
refusals. Admins cannot change balances or history."""
import auth
from banking import BankError, lock, find_id


def require_admin(cursor, user):
    """Check the database, not only what the menu remembers."""
    cursor.execute(
        "SELECT role, status FROM users WHERE user_id = %s FOR SHARE",
        (user["user_id"],))
    row = cursor.fetchone()
    if row is None or row["role"] != "admin" or row["status"] != "active":
        raise BankError("Admin access is required.")


def start(conn, user):
    cursor = conn.cursor(dictionary=True)
    require_admin(cursor, user)
    return cursor


def all_accounts(conn, user):
    cursor = start(conn, user)
    cursor.execute(
        "SELECT a.account_number, c.full_name, a.account_type, a.status, "
        "a.balance FROM accounts a "
        "JOIN customers c ON c.customer_id = a.customer_id "
        "ORDER BY a.account_id")
    rows = cursor.fetchall()
    auth.log(cursor, user["user_id"], "view_accounts", True)
    return rows


def change_status(conn, user, number, action):
    """action is 'freeze', 'unfreeze' or 'close'."""
    required, new = {"freeze": ("active", "frozen"),
                     "unfreeze": ("frozen", "active"),
                     "close": ("active", "closed")}[action]
    cursor = start(conn, user)
    # The same row lock as money actions, so they take turns.
    account = lock(cursor, find_id(cursor, number))
    if account is None:
        raise BankError("Account not found.")
    if account["status"] != required:
        raise BankError(f"Cannot {action}: the account is "
                        f"{account['status']}, not {required}.")
    if action == "close" and account["balance"] != 0:
        raise BankError("Cannot close: the balance is not zero.")
    cursor.execute("UPDATE accounts SET status = %s WHERE account_id = %s",
                   (new, account["account_id"]))
    auth.log(cursor, user["user_id"], action, True, number)


def set_login_lock(conn, user, username, locked):
    cursor = start(conn, user)
    cursor.execute(
        "SELECT user_id, role FROM users WHERE username = %s FOR UPDATE",
        (username,))
    target = cursor.fetchone()
    if target is None or target["role"] != "customer":
        raise BankError("Customer login not found.")
    # Both choices also clear the automatic lockout.
    cursor.execute(
        "UPDATE users SET status = %s, failed_attempts = 0, "
        "locked_until = NULL WHERE user_id = %s",
        ("locked" if locked else "active", target["user_id"]))
    auth.log(cursor, user["user_id"],
             "lock_login" if locked else "unlock_login", True, username)


def recent_logs(conn, user):
    cursor = start(conn, user)
    cursor.execute(
        "SELECT l.created_at, u.username, l.action, l.success, l.details "
        "FROM activity_logs l LEFT JOIN users u ON u.user_id = l.user_id "
        "ORDER BY l.log_id DESC LIMIT 20")
    rows = cursor.fetchall()
    auth.log(cursor, user["user_id"], "view_logs", True)
    return rows


def reconcile(conn, user):
    """Accounts whose stored balance differs from the ledger. Changes nothing."""
    cursor = start(conn, user)
    # One query, so balances and entries are read at the same moment.
    cursor.execute(
        "SELECT a.account_number, a.balance, "
        "COALESCE(SUM(IF(l.entry_type = 'credit', l.amount, -l.amount)), 0) "
        "AS ledger_total "
        "FROM accounts a "
        "LEFT JOIN ledger_entries l ON l.account_id = a.account_id "
        "GROUP BY a.account_id, a.account_number, a.balance "
        "HAVING a.balance <> ledger_total")
    rows = cursor.fetchall()
    auth.log(cursor, user["user_id"], "reconcile", not rows,
             f"{len(rows)} mismatches")
    return rows
