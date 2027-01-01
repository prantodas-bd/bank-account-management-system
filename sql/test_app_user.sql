-- Run while logged in as bank_app. Nothing is saved.
USE bank_system;
SELECT CURRENT_USER();

-- Part A: a full transfer must work, with no errors.
START TRANSACTION;
INSERT INTO customers (full_name, email, phone) VALUES ('Test', 't@example.com', '000');
SET @c = LAST_INSERT_ID();
INSERT INTO users (customer_id, username, password_hash, role) VALUES (@c, 'test_user', 'x', 'customer');
SET @u = LAST_INSERT_ID();
INSERT INTO accounts (account_number, customer_id, account_type, balance) VALUES ('9999999991', @c, 'savings', 500);
SET @a = LAST_INSERT_ID();
INSERT INTO accounts (account_number, customer_id, account_type) VALUES ('9999999992', @c, 'current');
SET @b = LAST_INSERT_ID();
SELECT account_id, balance FROM accounts WHERE account_id IN (@a, @b) ORDER BY account_id FOR UPDATE;
UPDATE accounts SET balance = balance - 500 WHERE account_id = @a;
UPDATE accounts SET balance = balance + 500 WHERE account_id = @b;
INSERT INTO transactions (type, source_account_id, destination_account_id, amount, created_by)
VALUES ('transfer', @a, @b, 500, @u);
SET @t = LAST_INSERT_ID();
INSERT INTO ledger_entries (transaction_id, account_id, entry_type, amount)
VALUES (@t, @a, 'debit', 500), (@t, @b, 'credit', 500);
INSERT INTO activity_logs (user_id, action, success) VALUES (@u, 'transfer', TRUE);
ROLLBACK;

-- Part B: all four must FAIL with "command denied".
UPDATE transactions SET amount = 1 WHERE FALSE;
DELETE FROM ledger_entries WHERE FALSE;
DELETE FROM activity_logs WHERE FALSE;
DELETE FROM customers WHERE FALSE;
