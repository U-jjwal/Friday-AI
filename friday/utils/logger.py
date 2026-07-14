"""
Structured logger — dual output to Rich console and local log file.

Every tool call (command run, file written, app opened) is logged with
timestamp, input, output, and success/failure status.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.logging import RichHandler
from rich.theme import Theme

# ── Custom Rich theme ────────────────────────────────────────────────────
FRIDAY_THEME = Theme(
    {
        "info": "cyan",
        "warning": "yellow bold",
        "error": "red bold",
        "success": "green bold",
        "tool": "magenta",
        "command": "bright_blue",
        "path": "bright_cyan underline",
    }
)

_console = Console(theme=FRIDAY_THEME, stderr=True)


def get_console() -> Console:
    """Return the shared Rich console instance."""
    return _console


class StructuredFileHandler(logging.FileHandler):
    """Writes JSON-lines to the log file for machine-parseable audit trail."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            entry = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "level": record.levelname,
                "module": record.module,
                "message": record.getMessage(),
            }
            # Attach extra structured data if present
            for key in ("tool", "input", "output", "success", "duration_ms"):
                val = getattr(record, key, None)
                if val is not None:
                    entry[key] = val

            self.stream.write(json.dumps(entry, default=str) + "\n")
            self.stream.flush()
        except Exception:
            self.handleError(record)


def setup_logger(
    level: str = "INFO",
    log_file: str = "friday.log",
) -> logging.Logger:
    """
    Configure and return the root ``friday`` logger.

    Parameters
    ----------
    level : str
        Logging level (DEBUG, INFO, WARNING, ERROR).
    log_file : str
        Path to the structured JSON-lines log file.
    """
    logger = logging.getLogger("friday")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Prevent duplicate handlers on re-init
    if logger.handlers:
        return logger

    # ── Rich console handler (human-readable) ──
    rich_handler = RichHandler(
        console=_console,
        show_time=True,
        show_path=False,
        markup=True,
        rich_tracebacks=True,
        tracebacks_show_locals=False,
    )
    rich_handler.setLevel(logging.DEBUG)
    logger.addHandler(rich_handler)

    # ── File handler (structured JSON-lines) ──
    log_path = Path(log_file)
    file_handler = StructuredFileHandler(str(log_path), encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    logger.addHandler(file_handler)

    return logger


def log_tool_call(
    tool_name: str,
    tool_input: Any,
    tool_output: Any,
    success: bool,
    duration_ms: float | None = None,
) -> None:
    """
    Convenience function to log a tool invocation with structured data.

    Shows in console via Rich and writes JSON to the log file.
    """
    logger = logging.getLogger("friday")
    status = "✓" if success else "✗"
    level = logging.INFO if success else logging.ERROR

    # Truncate long outputs for console readability
    output_preview = str(tool_output)[:500]

    logger.log(
        level,
        f"[tool]{status} {tool_name}[/tool] → {output_preview}",
        extra={
            "tool": tool_name,
            "input": tool_input,
            "output": tool_output,
            "success": success,
            "duration_ms": duration_ms,
        },
    )
