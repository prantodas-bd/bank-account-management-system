-- Adds temporary login lockout. Run once, as root.
USE bank_system;
ALTER TABLE users
    ADD COLUMN failed_attempts TINYINT UNSIGNED NOT NULL DEFAULT 0,
    ADD COLUMN locked_until DATETIME NULL;
