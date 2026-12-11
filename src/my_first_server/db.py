from typing import List, Optional, Tuple

import mysql.connector
from mysql.connector import Error

from .config import get_db_config


def get_connection():
    """Create and return a MySQL connection."""
    return mysql.connector.connect(
        **get_db_config().to_connect_kwargs()
    )


def get_employee_balance(employee_id: str) -> Optional[int]:
    """Return remaining leave days for an employee, or None if not found."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT balance FROM employees WHERE employee_id = %s",
            (employee_id,),
        )
        row = cur.fetchone()
        cur.close()
        return row[0] if row else None
    finally:
        conn.close()


def list_all_employees() -> List[Tuple[str, int]]:
    """Return all employees and their leave balances ordered by employee_id."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT employee_id, balance FROM employees ORDER BY employee_id")
        rows = cur.fetchall()
        cur.close()
        return [(row[0], row[1]) for row in rows]
    finally:
        conn.close()


def apply_employee_leave(employee_id: str, leave_dates: List[str]) -> Tuple[bool, str]:
    """Deduct leave balance and record leave dates in a single transaction."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT balance FROM employees WHERE employee_id = %s FOR UPDATE",
            (employee_id,),
        )
        row = cur.fetchone()
        if not row:
            conn.rollback()
            return False, "Employee ID not found."

        available_balance = row[0]
        requested_days = len(leave_dates)
        if available_balance < requested_days:
            conn.rollback()
            return (
                False,
                f"Insufficient leave balance. You requested {requested_days} day(s) but have only {available_balance}.",
            )

        new_balance = available_balance - requested_days
        cur.execute(
            "UPDATE employees SET balance = %s WHERE employee_id = %s",
            (new_balance, employee_id),
        )
        cur.executemany(
            "INSERT INTO leave_history (employee_id, leave_date) VALUES (%s, %s)",
            [(employee_id, d) for d in leave_dates],
        )
        conn.commit()
        cur.close()
        return (
            True,
            f"Leave applied for {requested_days} day(s). Remaining balance: {new_balance}.",
        )
    except Error as exc:
        conn.rollback()
        if getattr(exc, "errno", None) == 1062:
            return False, "One or more requested leave dates are already applied."
        raise
    finally:
        conn.close()


def get_employee_leave_history(employee_id: str) -> Optional[List[str]]:
    """Return sorted YYYY-MM-DD leave dates for an employee, or None if not found."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT 1 FROM employees WHERE employee_id = %s",
            (employee_id,),
        )
        if not cur.fetchone():
            cur.close()
            return None

        cur.execute(
            "SELECT DATE_FORMAT(leave_date, '%Y-%m-%d') FROM leave_history WHERE employee_id = %s ORDER BY leave_date",
            (employee_id,),
        )
        dates = [row[0] for row in cur.fetchall()]
        cur.close()
        return dates
    finally:
        conn.close()
