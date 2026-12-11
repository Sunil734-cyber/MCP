---
name: leave_management
description: How to answer leave-balance, leave-application, and leave-history requests. Invoke when a user asks about leave days, balances, applying for leave, or leave history.
---

# Leave Management

## When to use
Use this skill whenever the user asks about leave: remaining days, applying for
future leave, or viewing past leave.

## Tools (from the MCP server)
- `get_leave_balance(employee_id)` - remaining leave days for one employee.
- `apply_leave(employee_id, leave_dates)` - apply leave for future YYYY-MM-DD dates.
- `get_leave_history(employee_id)` - past leave dates for one employee.

## How to do the job
1. Identify the `employee_id` (for example `E001`). If the user did not give one, ask.
2. Pick the single tool that matches the request:
   - "how many days left" -> `get_leave_balance`
   - "apply / book leave" -> `apply_leave`
   - "history / past leave" -> `get_leave_history`
3. If a tool replies "Employee ID not found.", say so; do not invent data.
4. Report the tool's answer back in a short, plain sentence.

## Rules
- Never make up balances or dates; only report what the tools return.
- Leave dates must be future dates in `YYYY-MM-DD` form.
- For policy questions (carry-over, caps), read `references/policy.md`.
