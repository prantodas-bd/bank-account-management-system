-- Least-privilege permissions for the application user.
-- Run as root, after creating 'bank_app'@'localhost'. No password is stored here.
GRANT SELECT, INSERT, UPDATE ON bank_system.customers TO 'bank_app'@'localhost';
GRANT SELECT, INSERT, UPDATE ON bank_system.users     TO 'bank_app'@'localhost';
GRANT SELECT, INSERT, UPDATE ON bank_system.accounts  TO 'bank_app'@'localhost';

-- History tables are append-only for the application.
GRANT SELECT, INSERT ON bank_system.transactions   TO 'bank_app'@'localhost';
GRANT SELECT, INSERT ON bank_system.ledger_entries TO 'bank_app'@'localhost';
GRANT SELECT, INSERT ON bank_system.activity_logs  TO 'bank_app'@'localhost';
