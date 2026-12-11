-- LeaveManager TiDB Cloud SQL Queries
-- Database: Leave

-- 1. Create and select the Leave database (TiDB syntax)
SHOW DATABASES;
CREATE DATABASE IF NOT EXISTS `Leave`;
USE `Leave`;

-- 2. Create tables (TiDB Cloud / MySQL 8.0 compatible)
CREATE TABLE IF NOT EXISTS employees (
    employee_id VARCHAR(50) PRIMARY KEY,
    balance INT NOT NULL DEFAULT 20
);

CREATE TABLE IF NOT EXISTS leave_history (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    employee_id VARCHAR(50) NOT NULL,
    leave_date DATE NOT NULL,
    UNIQUE KEY uq_employee_date (employee_id, leave_date),
    KEY idx_leave_employee_date (employee_id, leave_date),
    CONSTRAINT fk_leave_employee FOREIGN KEY (employee_id)
        REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- 3. Seed initial sample data (idempotent)
INSERT IGNORE INTO employees (employee_id, balance) VALUES
    ('E001', 18),
    ('E002', 20);

INSERT IGNORE INTO leave_history (employee_id, leave_date) VALUES
    ('E001', '2024-12-25'),
    ('E001', '2025-01-01');

-- 4. Inspect tables and schema
SHOW TABLES;
DESCRIBE employees;
DESCRIBE leave_history;

-- 5. View all employees and their leave balances
SELECT employee_id, balance
FROM employees
ORDER BY employee_id;

-- 6. View all leave history records
SELECT id, employee_id, DATE_FORMAT(leave_date, '%Y-%m-%d') AS leave_date
FROM leave_history
ORDER BY employee_id, leave_date;

-- 7. View employee balances alongside their leave dates
SELECT
    e.employee_id,
    e.balance,
    DATE_FORMAT(lh.leave_date, '%Y-%m-%d') AS leave_date
FROM employees e
LEFT JOIN leave_history lh
    ON e.employee_id = lh.employee_id
ORDER BY e.employee_id, lh.leave_date;

-- 8. Check a specific employee's balance and history
SELECT employee_id, balance
FROM employees
WHERE employee_id = 'E001';

SELECT DATE_FORMAT(leave_date, '%Y-%m-%d') AS leave_date
FROM leave_history
WHERE employee_id = 'E001'
ORDER BY leave_date;

-- 9. Add a new employee (example)
-- INSERT INTO employees (employee_id, balance) VALUES ('E003', 20);

-- 10. Reset or update an employee's leave balance (example)
-- UPDATE employees SET balance = 20 WHERE employee_id = 'E001';
