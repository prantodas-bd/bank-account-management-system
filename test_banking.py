"""Money rules against the real database. Every test is rolled back."""
import unittest
import uuid
from decimal import Decimal

import auth
import banking
from db import get_connection


class BankingTests(unittest.TestCase):
    def setUp(self):
        self.context = get_connection()
        self.conn = self.context.__enter__()
        self.alice = self.make_customer()
        self.bob = self.make_customer()
        self.a = banking.open_account(self.conn, self.alice, "savings")
        self.b = banking.open_account(self.conn, self.bob, "current")
        banking.deposit(self.conn, self.alice, self.a, Decimal("1000"))

    def tearDown(self):
        self.conn.rollback()
        self.context.__exit__(None, None, None)

    def make_customer(self):
        tag = uuid.uuid4().hex[:8]
        auth.register_customer(
            self.conn, "Test User", tag + "@example.com",
            str(uuid.uuid4().int)[:12], "test_" + tag, "Correct-Pass-1")
        return auth.login(self.conn, "test_" + tag, "Correct-Pass-1")

    def balance(self, user):
        return banking.list_accounts(self.conn, user)[0]["balance"]

    def refused(self, work, *args):
        with self.assertRaises(banking.BankError):
            work(self.conn, *args)
        self.assertEqual(self.balance(self.alice), Decimal("1000"))

    def test_withdraw(self):
        banking.withdraw(self.conn, self.alice, self.a, Decimal("300.50"))
        self.assertEqual(self.balance(self.alice), Decimal("699.50"))

    def test_overdraft_is_refused(self):
        self.refused(banking.withdraw, self.alice, self.a, Decimal("1000.01"))

    def test_limit_is_enforced(self):
        self.refused(banking.withdraw, self.alice, self.a, Decimal("50000.01"))

    def test_cannot_use_another_customers_account(self):
        self.refused(banking.withdraw, self.bob, self.a, Decimal("1"))

    def test_transfer_moves_money(self):
        banking.transfer(self.conn, self.alice, self.a, self.b, Decimal("400"))
        self.assertEqual(self.balance(self.alice), Decimal("600"))
        self.assertEqual(self.balance(self.bob), Decimal("400"))

    def test_transfer_to_same_account_is_refused(self):
        self.refused(banking.transfer, self.alice, self.a, self.a, Decimal("1"))

    def test_frozen_account_is_refused(self):
        self.conn.cursor().execute(
            "UPDATE accounts SET status = 'frozen' "
            "WHERE account_number = %s", (self.a,))
        self.refused(banking.withdraw, self.alice, self.a, Decimal("1"))

    def test_history_is_newest_first(self):
        banking.withdraw(self.conn, self.alice, self.a, Decimal("100"))
        rows = banking.history(self.conn, self.alice, self.a)
        self.assertEqual([r["type"] for r in rows], ["withdrawal", "deposit"])

    def test_bad_amounts_are_refused(self):
        for text in ("", "abc", "-5", "0", "1.005", "1e5", "NaN"):
            with self.assertRaises(banking.BankError, msg=text):
                banking.parse_amount(text)


if __name__ == "__main__":
    unittest.main()
