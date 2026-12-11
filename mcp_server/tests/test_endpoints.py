import asyncio
from datetime import date, timedelta
import os
import unittest
from unittest.mock import patch

import my_first_server
from my_first_server.config import get_server_config
from my_first_server.endpoints import _validate_future_dates


def _tool_text(result) -> str:
    """Extract text from a FastMCP call_tool result.

    A tool that returns a ``str`` gets an output schema, so call_tool returns a
    ``(unstructured_content, structured_content)`` tuple. Unwrap that first.
    """
    if isinstance(result, tuple):
        result = result[0]
    if isinstance(result, dict):
        return result.get("text", "")
    return "".join(getattr(block, "text", "") for block in result)


class ValidateFutureDatesTests(unittest.TestCase):
    def test_valid_future_dates(self) -> None:
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        next_week = (date.today() + timedelta(days=7)).isoformat()
        self.assertIsNone(_validate_future_dates([tomorrow, next_week]))

    def test_rejects_empty_list(self) -> None:
        self.assertEqual(
            _validate_future_dates([]),
            "Please provide at least one leave date.",
        )

    def test_rejects_duplicate_dates(self) -> None:
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        self.assertEqual(
            _validate_future_dates([tomorrow, tomorrow]),
            "Duplicate leave dates are not allowed.",
        )

    def test_rejects_today_and_past_dates(self) -> None:
        today = date.today().isoformat()
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        expected = "Leave dates must be valid future dates in YYYY-MM-DD format."
        self.assertEqual(_validate_future_dates([today]), expected)
        self.assertEqual(_validate_future_dates([yesterday]), expected)

    def test_rejects_invalid_format(self) -> None:
        self.assertEqual(
            _validate_future_dates(["2099/01/01"]),
            "Leave dates must be valid future dates in YYYY-MM-DD format.",
        )


class McpRegistrationTests(unittest.TestCase):
    def test_expected_tools_registered(self) -> None:
        tools = asyncio.run(my_first_server.mcp.list_tools())
        tool_names = {tool.name for tool in tools}
        self.assertEqual(
            tool_names,
            {
                "get_leave_balance",
                "list_employees",
                "apply_leave",
                "get_leave_history",
                "get_greeting",
            },
        )


class ToolExecutionTests(unittest.TestCase):
    @patch("my_first_server.endpoints.get_employee_balance")
    def test_get_leave_balance_returns_balance(self, mock_balance) -> None:
        mock_balance.return_value = 16
        result = asyncio.run(
            my_first_server.mcp.call_tool("get_leave_balance", {"employee_id": "E001"})
        )
        self.assertIn("16", _tool_text(result))

    @patch("my_first_server.endpoints.get_employee_balance")
    def test_get_leave_balance_handles_unknown_employee(self, mock_balance) -> None:
        mock_balance.return_value = None
        result = asyncio.run(
            my_first_server.mcp.call_tool("get_leave_balance", {"employee_id": "X999"})
        )
        self.assertIn("not found", _tool_text(result))

    @patch("my_first_server.endpoints.list_all_employees")
    def test_list_employees_defaults_to_ids_only(self, mock_list) -> None:
        mock_list.return_value = [("E001", 16), ("E002", 10)]
        result = asyncio.run(my_first_server.mcp.call_tool("list_employees", {}))
        text = _tool_text(result)
        self.assertIn("E001", text)
        self.assertNotIn("16", text)

    @patch("my_first_server.endpoints.list_all_employees")
    def test_list_employees_include_balance(self, mock_list) -> None:
        mock_list.return_value = [("E001", 16)]
        result = asyncio.run(
            my_first_server.mcp.call_tool("list_employees", {"include_balance": True})
        )
        text = _tool_text(result)
        self.assertIn("E001", text)
        self.assertIn("16", text)


class ServerConfigTests(unittest.TestCase):
    def test_defaults_to_stdio(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            cfg = get_server_config()
            self.assertEqual(cfg.transport, "stdio")
            self.assertEqual(cfg.host, "0.0.0.0")
            self.assertEqual(cfg.port, 8000)

    def test_reads_cloud_run_port_and_transport(self) -> None:
        with patch.dict(
            os.environ,
            {"MCP_TRANSPORT": "streamable-http", "PORT": "9090"},
            clear=True,
        ):
            cfg = get_server_config()
            self.assertEqual(cfg.transport, "streamable-http")
            self.assertEqual(cfg.port, 9090)


class StartupTests(unittest.TestCase):
    @patch("my_first_server.db.get_connection")
    @patch("my_first_server.mcp.run")
    def test_startup_does_not_initialize_database(
        self, mock_run, mock_get_connection
    ) -> None:
        my_first_server.main()

        mock_run.assert_called_once_with(transport="stdio")
        mock_get_connection.assert_not_called()


if __name__ == "__main__":
    unittest.main()
