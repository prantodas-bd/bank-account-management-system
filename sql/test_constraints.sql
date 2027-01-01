-- Tests 1-6 must each FAIL with an error. Nothing is saved.
USE bank_system;
START TRANSACTION;

INSERT INTO customers (full_name, email, phone) VALUES ('Test', 't@example.com', '000');
SET @c = LAST_INSERT_ID();
INSERT INTO users (customer_id, username, password_hash, role) VALUES (@c, 'test_user', 'x', 'customer');
SET @u = LAST_INSERT_ID();
INSERT INTO accounts (account_number, customer_id, account_type) VALUES ('9999999999', @c, 'savings');
SET @a = LAST_INSERT_ID();

-- 1: negative balance
UPDATE accounts SET balance = -1 WHERE account_id = @a;
-- 2: duplicate username
INSERT INTO users (username, password_hash, role) VALUES ('test_user', 'x', 'admin');
-- 3: admin linked to a customer
INSERT INTO users (customer_id, username, password_hash, role) VALUES (@c, 'bad_admin', 'x', 'admin');
-- 4: account for a customer who does not exist
INSERT INTO accounts (account_number, customer_id, account_type) VALUES ('8888888888', -1, 'savings');
-- 5: transfer to the same account
INSERT INTO transactions (type, source_account_id, destination_account_id, amount, created_by)
VALUES ('transfer', @a, @a, 500, @u);
-- 6: zero amount
INSERT INTO transactions (type, destination_account_id, amount, created_by)
VALUES ('deposit', @a, 0, @u);

ROLLBACK;
SELECT COUNT(*) AS test_rows_left FROM customers WHERE email = 't@example.com';
