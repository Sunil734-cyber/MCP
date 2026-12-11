# MCP Tools & Resources

This server exposes leave-management tools and a greeting resource through FastMCP, defined in [`src/my_first_server/endpoints.py`](../src/my_first_server/endpoints.py).

## `list_employees`

Lists the employees, ordered by `employee_id`.

### Parameters

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `include_balance` | boolean | No | Defaults to `false`. When `true`, each line also shows the employee's remaining leave balance. |

### Response

With `include_balance: false` (default):

```text
E001
E002
```

With `include_balance: true`:

```text
E001: 18 leave days remaining
E002: 20 leave days remaining
```

If no employees exist, returns `No employees found.`.

## `get_leave_balance`

Checks the remaining leave balance for an employee.

### Parameters

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `employee_id` | string | Yes | Employee identifier, such as `E001` |

### Response

```text
E001 has 18 leave days remaining.
```

An unknown employee returns `Employee ID not found.`.

## `apply_leave`

Applies leave for unique future dates in `YYYY-MM-DD` format and deducts one day from the employee's balance per date inside a MySQL transaction.

### Parameters

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `employee_id` | string | Yes | Employee identifier |
| `leave_dates` | string array | Yes | Unique future dates in `YYYY-MM-DD` format |

### Example

```json
{
  "employee_id": "E001",
  "leave_dates": ["2099-04-17", "2099-05-01"]
}
```

### Response

```text
Leave applied for 2 day(s). Remaining balance: 16.
```

Rejects empty lists, duplicate dates, today/past/invalid dates, unknown employees, already-applied dates, and requests exceeding the available balance.

## `get_leave_history`

Returns the sorted dates for which an employee has taken leave.

### Parameters

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `employee_id` | string | Yes | Employee identifier |

### Response

```text
Leave history for E001: 2024-12-25, 2025-01-01
```

## `get_greeting` (Tool) & `greeting://{name}` (Resource)

Generates a personalized greeting for `name`.

### Parameters / URI

- Tool: `get_greeting(name: str)`
- Resource URI: `greeting://Alex`

### Response

```text
Hello, Alex! How can I assist you with leave management today?
```
