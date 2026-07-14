"""
hooks.py — Lifecycle hooks for logging and error handling.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from google.antigravity.hooks import PostToolCallHook
from google.antigravity.types import ToolResult

logger = logging.getLogger("friday")


class ToolCallLogger(PostToolCallHook):
    """Logs all tool calls visibly to the terminal."""

    def run(self, context, data: ToolResult) -> None:
        tool_name = data.name
        success = data.error is None
        tool_output = data.result if success else data.error

        # Visibly log the tool execution to the terminal
        from friday.utils.logger import get_console
        console = get_console()
        color = "green" if success else "red"
        icon = "✅" if success else "❌"
        
        # Clean up output for display if it's too long
        out_str = str(tool_output)
        if len(out_str) > 300:
            out_str = out_str[:300] + "... [truncated]"

        console.print(
            f"[{color}]{icon} Tool Executed:[/] [bold]{tool_name}[/bold]\n"
            f"  [dim]Result:[/] {out_str}"
        )

    def on_tool_error(self, tool_name: str, error: Exception) -> str | None:
        logger.error(f"Tool error: {tool_name} - {error}")
        return (
            f"The tool '{tool_name}' encountered an error: {error}. "
            f"Please try a different approach or ask the user for help."
        )
