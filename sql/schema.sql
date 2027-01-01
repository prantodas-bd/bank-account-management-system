-- Bank Account Management System: database schema (MySQL 8.0.16 or later)
CREATE DATABASE bank_system CHARACTER SET utf8mb4;
USE bank_system;

CREATE TABLE customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL,
    email       VARCHAR(150) NOT NULL UNIQUE,
    phone       VARCHAR(20)  NOT NULL UNIQUE,
    status      ENUM('active', 'inactive') NOT NULL DEFAULT 'active',
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Logins. A customer login links to one customer; an admin links to none.
CREATE TABLE users (
    user_id       INT AUTO_INCREMENT PRIMARY KEY,
    customer_id   INT NULL UNIQUE,
    username      VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(100) NOT NULL,
    role          ENUM('customer', 'admin') NOT NULL,
    status        ENUM('active', 'locked') NOT NULL DEFAULT 'active',
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CONSTRAINT chk_user_role CHECK (
        (role = 'customer' AND customer_id IS NOT NULL) OR
        (role = 'admin' AND customer_id IS NULL)
    )
);

CREATE TABLE accounts (
    account_id     INT AUTO_INCREMENT PRIMARY KEY,
    account_number CHAR(10) NOT NULL UNIQUE,
    customer_id    INT NOT NULL,
    account_type   ENUM('savings', 'current') NOT NULL,
    status         ENUM('active', 'frozen', 'closed') NOT NULL DEFAULT 'active',
    balance        DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CONSTRAINT chk_balance CHECK (balance >= 0)
);

-- One row per completed money action.
CREATE TABLE transactions (
    transaction_id         BIGINT AUTO_INCREMENT PRIMARY KEY,
    type                   ENUM('deposit', 'withdrawal', 'transfer') NOT NULL,
    source_account_id      INT NULL,
    destination_account_id INT NULL,
    amount                 DECIMAL(15, 2) NOT NULL,
    created_by             INT NOT NULL,
    created_at             TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (source_account_id) REFERENCES accounts (account_id),
    FOREIGN KEY (destination_account_id) REFERENCES accounts (account_id),
    FOREIGN KEY (created_by) REFERENCES users (user_id),
    CONSTRAINT chk_txn_amount CHECK (amount > 0),
    CONSTRAINT chk_txn_accounts CHECK (
        (type = 'deposit' AND source_account_id IS NULL
            AND destination_account_id IS NOT NULL) OR
        (type = 'withdrawal' AND source_account_id IS NOT NULL
            AND destination_account_id IS NULL) OR
        (type = 'transfer' AND source_account_id IS NOT NULL
            AND destination_account_id IS NOT NULL
            AND source_account_id <> destination_account_id)
    )
);

-- Debit and credit lines: the audit trail for balances.
CREATE TABLE ledger_entries (
    entry_id       BIGINT AUTO_INCREMENT PRIMARY KEY,
    transaction_id BIGINT NOT NULL,
    account_id     INT NOT NULL,
    entry_type     ENUM('debit', 'credit') NOT NULL,
    amount         DECIMAL(15, 2) NOT NULL,
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (transaction_id, entry_type),
    FOREIGN KEY (transaction_id) REFERENCES transactions (transaction_id),
    FOREIGN KEY (account_id) REFERENCES accounts (account_id),
    CONSTRAINT chk_entry_amount CHECK (amount > 0)
);

-- Who did what, including failed attempts.
CREATE TABLE activity_logs (
    log_id     BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT NULL,  -- empty when the username is unknown
    action     VARCHAR(50) NOT NULL,
    success    BOOLEAN NOT NULL,
    details    VARCHAR(255),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (user_id)
);
