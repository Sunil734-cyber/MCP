---
name: employee_directory
description: How to list employees and their balances. Invoke when a user asks to list employees, see all staff, or list employees with their remaining leave.
---

# Employee Directory

## When to use
Use this skill when the user asks to list employees or see the staff roster.

## Tool (from the MCP server)
- `list_employees(include_balance)` - lists employees.

## How to do the job
1. Decide whether the user also asked for balances / remaining days.
   - Just "list employees" -> `list_employees()` (IDs only).
   - "list employees and their leave balance" -> `list_employees(include_balance=True)`.
2. Return the tool's output as-is.

## Rules
- Never fabricate employee IDs or balances.
