"""Tests against the real database. Every test is rolled back."""
import unittest
import uuid

import auth
from db import get_connection

PASSWORD = "Correct-Pass-1"


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.context = get_connection()
        self.conn = self.context.__enter__()
        tag = uuid.uuid4().hex[:8]
        self.name = "test_" + tag
        self.phone = str(uuid.uuid4().int)[:12]
        auth.register_customer(self.conn, "Test User", tag + "@example.com",
                               self.phone, self.name, PASSWORD)

    def tearDown(self):
        self.conn.rollback()
        self.context.__exit__(None, None, None)

    def query(self, sql):
        cursor = self.conn.cursor()
        cursor.execute(sql, (self.name,))
        return cursor.fetchone()

    def fail(self, times):
        for _ in range(times):
            self.assertIsNone(auth.login(self.conn, self.name, "wrong-pass"))

    def test_password_is_hashed(self):
        stored = self.query(
            "SELECT password_hash FROM users WHERE username = %s")[0]
        self.assertNotEqual(stored, PASSWORD)
        self.assertTrue(stored.startswith("$2b$"))

    def test_correct_password_logs_in(self):
        user = auth.login(self.conn, self.name, PASSWORD)
        self.assertEqual(user["role"], "customer")

    def test_unknown_user_is_rejected(self):
        self.assertIsNone(auth.login(self.conn, "no_such_user", PASSWORD))

    def test_success_resets_the_count(self):
        self.fail(4)
        self.assertIsNotNone(auth.login(self.conn, self.name, PASSWORD))
        self.fail(4)
        self.assertIsNotNone(auth.login(self.conn, self.name, PASSWORD))

    def test_five_failures_lock_login(self):
        self.fail(5)
        self.assertIsNone(auth.login(self.conn, self.name, PASSWORD))

    def test_lock_expires(self):
        self.fail(5)
        self.conn.cursor().execute(
            "UPDATE users SET locked_until = NOW() - INTERVAL 1 SECOND "
            "WHERE username = %s", (self.name,))
        self.assertIsNotNone(auth.login(self.conn, self.name, PASSWORD))

    def test_short_password_is_refused(self):
        with self.assertRaises(ValueError):
            auth.hash_password("short")


if __name__ == "__main__":
    unittest.main()
