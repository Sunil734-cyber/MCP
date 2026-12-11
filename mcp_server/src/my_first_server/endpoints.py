"""MCP tool registration for the LeaveManager server.

This module exposes the MCP *tools* - the atomic functions the agent can call.
Business-level "skills" (the step-by-step instructions that tell the agent *how*
to do a job, plus any bundled files) live with the agent in
``../agent/skills/<skill>/SKILL.md``.
"""

from datetime import date
from typing import List, Optional

from mcp.server.fastmcp import FastMCP

from .db import (
    apply_employee_leave,
    get_employee_balance,
    get_employee_leave_history,
    list_all_employees,
)


def _validate_future_dates(leave_dates: List[str]) -> Optional[str]:
    """Validate that all requested dates are unique future dates in YYYY-MM-DD format."""
    if not leave_dates:
        return "Please provide at least one leave date."
    if len(set(leave_dates)) != len(leave_dates):
        return "Duplicate leave dates are not allowed."

    today = date.today()
    for leave_date in leave_dates:
        try:
            parsed_date = date.fromisoformat(leave_date)
        except ValueError:
            return "Leave dates must be valid future dates in YYYY-MM-DD format."
        if parsed_date.isoformat() != leave_date or parsed_date <= today:
            return "Leave dates must be valid future dates in YYYY-MM-DD format."
    return None


def register_endpoints(mcp: FastMCP) -> None:
    """Register the MCP tools on the server."""

    @mcp.tool()
    def get_leave_balance(employee_id: str) -> str:
        """Check how many leave days are left for the employee"""
        balance = get_employee_balance(employee_id)
        if balance is not None:
            return f"{employee_id} has {balance} leave days remaining."
        return "Employee ID not found."

    @mcp.tool()
    def list_employees(include_balance: bool = False) -> str:
        """List the employees.

        Returns employee IDs only by default. Set include_balance to True only when the
        user also asks for leave balances / remaining days.
        """
        employees = list_all_employees()
        if not employees:
            return "No employees found."
        if include_balance:
            lines = [f"{emp_id}: {balance} leave days remaining" for emp_id, balance in employees]
        else:
            lines = [str(emp_id) for emp_id, _ in employees]
        return "\n".join(lines)

    @mcp.tool()
    def apply_leave(employee_id: str, leave_dates: List[str]) -> str:
        """Apply leave for future dates in YYYY-MM-DD format."""
        error = _validate_future_dates(leave_dates)
        if error:
            return error
        _, message = apply_employee_leave(employee_id, leave_dates)
        return message

    @mcp.tool()
    def get_leave_history(employee_id: str) -> str:
        """Get leave history for the employee"""
        dates = get_employee_leave_history(employee_id)
        if dates is None:
            return "Employee ID not found."
        history = ", ".join(dates) if dates else "No leaves taken."
        return f"Leave history for {employee_id}: {history}"

    # --- Legacy demo ---------------------------------------------------------
    @mcp.tool()
    def get_greeting(name: str) -> str:
        """Get a personalized greeting"""
        return f"Hello, {name}! How can I assist you with leave management today?"

    @mcp.resource("greeting://{name}")
    def get_greeting_resource(name: str) -> str:
        """Get a personalized greeting resource"""
        return get_greeting(name)
