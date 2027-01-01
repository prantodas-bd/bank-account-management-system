"""Registration and login rules. The caller decides when to commit."""
import re

import bcrypt

MAX_ATTEMPTS = 5
LOCK_MINUTES = 15
LOGIN_FAILED = ("Username or password is incorrect. "
                "Too many attempts may temporarily lock login.")

# Checked when the username is unknown, so both cases take similar time.
DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt())


def check_username(username):
    if not re.fullmatch(r"[A-Za-z0-9_]{3,30}", username):
        raise ValueError("Username: 3-30 letters, numbers or underscores.")


def check_password(password):
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    if len(password.encode()) > 72:
        raise ValueError("Password is too long (maximum 72 bytes).")


def hash_password(password):
    check_password(password)
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def log(cursor, user_id, action, success, details=None):
    cursor.execute(
        "INSERT INTO activity_logs (user_id, action, success, details) "
        "VALUES (%s, %s, %s, %s)",
        (user_id, action, success, details),
    )


def register_customer(conn, full_name, email, phone, username, password):
    """Create the customer and the login together. Returns the user id."""
    full_name, email, phone = full_name.strip(), email.strip(), phone.strip()
    if not 2 <= len(full_name) <= 100:
        raise ValueError("Name must be 2-100 characters.")
    if len(email) > 150 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Enter a valid email address.")
    if not re.fullmatch(r"\+?[0-9]{8,15}", phone):
        raise ValueError("Phone: 8-15 digits, optionally starting with +.")
    check_username(username)
    password_hash = hash_password(password)

    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO customers (full_name, email, phone) VALUES (%s, %s, %s)",
        (full_name, email, phone),
    )
    cursor.execute(
        "INSERT INTO users (customer_id, username, password_hash, role) "
        "VALUES (%s, %s, %s, 'customer')",
        (cursor.lastrowid, username, password_hash),
    )
    user_id = cursor.lastrowid
    log(cursor, user_id, "register", True)
    cursor.close()
    return user_id


def login(conn, username, password):
    """Return the user's details, or None. Commit after either result."""
    cursor = conn.cursor(dictionary=True)
    # FOR UPDATE: simultaneous guesses must wait their turn.
    cursor.execute(
        "SELECT user_id, customer_id, username, password_hash, role, status, "
        "failed_attempts, locked_until > NOW() AS is_locked "
        "FROM users WHERE username = %s FOR UPDATE",
        (username,),
    )
    user = cursor.fetchone()
    stored = user["password_hash"].encode() if user else DUMMY_HASH
    secret = password.encode()
    matches = len(secret) <= 72 and bcrypt.checkpw(secret, stored)

    result = None
    if user is None:
        log(cursor, None, "login", False, "unknown username")
    elif user["status"] == "locked":
        log(cursor, user["user_id"], "login", False, "locked by admin")
    elif user["is_locked"]:
        log(cursor, user["user_id"], "login", False, "temporarily locked")
    elif matches:
        cursor.execute(
            "UPDATE users SET failed_attempts = 0, locked_until = NULL "
            "WHERE user_id = %s", (user["user_id"],))
        log(cursor, user["user_id"], "login", True)
        result = {k: user[k] for k in
                  ("user_id", "customer_id", "username", "role")}
    else:
        attempts = user["failed_attempts"] + 1
        if attempts >= MAX_ATTEMPTS:
            # Start the lock, and reset the count for after it ends.
            cursor.execute(
                "UPDATE users SET failed_attempts = 0, "
                "locked_until = NOW() + INTERVAL %s MINUTE "
                "WHERE user_id = %s", (LOCK_MINUTES, user["user_id"]))
            log(cursor, user["user_id"], "login", False, "lock started")
        else:
            cursor.execute(
                "UPDATE users SET failed_attempts = %s WHERE user_id = %s",
                (attempts, user["user_id"]))
            log(cursor, user["user_id"], "login", False, "wrong password")
    cursor.close()
    return result
