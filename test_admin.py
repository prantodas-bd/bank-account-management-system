"""Admin rules against the real database. Every test is rolled back."""
import unittest
import uuid
from decimal import Decimal

import admin
import auth
import banking
from db import get_connection

PASSWORD = "Correct-Pass-1"


class AdminTests(unittest.TestCase):
    def setUp(self):
        self.context = get_connection()
        self.conn = self.context.__enter__()
        tag = uuid.uuid4().hex[:8]
        self.name = "test_" + tag
        auth.register_customer(
            self.conn, "Test User", tag + "@example.com",
            str(uuid.uuid4().int)[:12], self.name, PASSWORD)
        self.customer = auth.login(self.conn, self.name, PASSWORD)
        self.number = banking.open_account(self.conn, self.customer, "savings")

        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO users (username, password_hash, role) "
            "VALUES (%s, 'x', 'admin')", ("adm_" + tag,))
        self.admin = {"user_id": cursor.lastrowid}

    def tearDown(self):
        self.conn.rollback()
        self.context.__exit__(None, None, None)

    def change(self, action):
        admin.change_status(self.conn, self.admin, self.number, action)

    def deposit(self, amount="100"):
        banking.deposit(self.conn, self.customer, self.number, Decimal(amount))

    def mismatches(self):
        return [row["account_number"]
                for row in admin.reconcile(self.conn, self.admin)]

    def test_customer_cannot_use_admin_actions(self):
        with self.assertRaises(banking.BankError):
            admin.all_accounts(self.conn, self.customer)

    def test_freeze_blocks_money_until_unfrozen(self):
        self.change("freeze")
        with self.assertRaises(banking.BankError):
            self.deposit()
        self.change("unfreeze")
        self.deposit()

    def test_cannot_close_with_money(self):
        self.deposit()
        with self.assertRaises(banking.BankError):
            self.change("close")

    def test_close_is_permanent(self):
        self.change("close")
        for action in ("freeze", "unfreeze", "close"):
            with self.assertRaises(banking.BankError):
                self.change(action)
        with self.assertRaises(banking.BankError):
            self.deposit()

    def test_lock_and_unlock_login(self):
        admin.set_login_lock(self.conn, self.admin, self.name, True)
        self.assertIsNone(auth.login(self.conn, self.name, PASSWORD))
        admin.set_login_lock(self.conn, self.admin, self.name, False)
        self.assertIsNotNone(auth.login(self.conn, self.name, PASSWORD))

    def test_locked_session_cannot_act(self):
        other = banking.open_account(self.conn, self.customer, "current")
        self.deposit()
        admin.set_login_lock(self.conn, self.admin, self.name, True)
        one = Decimal("1")
        attempts = (
            (banking.open_account, "savings"),
            (banking.deposit, self.number, one),
            (banking.withdraw, self.number, one),
            (banking.transfer, self.number, other, one),
        )
        for work, *args in attempts:
            with self.assertRaisesRegex(banking.BankError, "locked"):
                work(self.conn, self.customer, *args)
        admin.set_login_lock(self.conn, self.admin, self.name, False)
        self.deposit()

    def test_reconcile_reports_but_does_not_fix(self):
        self.deposit()
        self.assertNotIn(self.number, self.mismatches())
        self.conn.cursor().execute(
            "UPDATE accounts SET balance = 999 WHERE account_number = %s",
            (self.number,))
        self.assertIn(self.number, self.mismatches())
        self.assertIn(self.number, self.mismatches())  # still not "fixed"

    def test_logs_are_limited_to_20(self):
        for _ in range(25):
            auth.log(self.conn.cursor(), None, "test", True)
        self.assertEqual(
            len(admin.recent_logs(self.conn, self.admin)), 20)


if __name__ == "__main__":
    unittest.main()
