"""
shell.py — The ONE central shell execution tool.

Every shell command in the entire codebase goes through `run_shell()`.
No other module may call subprocess directly.
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
import time
from typing import Any

from friday.config import FridayConfig
from friday.utils.logger import log_tool_call

logger = logging.getLogger("friday")

# Module-level reference set by core.py at agent init time
_config: FridayConfig | None = None

# Store last command's stderr for diagnostics module
_last_stderr: str = ""


def set_config(config: FridayConfig) -> None:
    """Inject the global config (called once at startup from core.py)."""
    global _config
    _config = config


def get_last_stderr() -> str:
    """Return the stderr output of the last shell command (used by diagnostics)."""
    return _last_stderr


def _is_command_safe(command: str) -> bool:
    """Check if a command matches the safe-command allowlist."""
    if _config is None:
        return False
    cmd_stripped = command.strip()
    all_safe = list(_config.SAFE_COMMANDS) + _config.extra_allowed_commands
    for safe in all_safe:
        if cmd_stripped == safe or cmd_stripped.startswith(safe + " "):
            return True
    return False


def _is_command_denied(command: str) -> bool:
    """Check if a command matches the destructive deny-list."""
    if _config is None:
        return True
    cmd_lower = command.lower().strip()
    for pattern in _config.DENIED_PATTERNS:
        if pattern in cmd_lower:
            return True
    # Block bare sudo by default (ask_user handles it)
    if cmd_lower.startswith("sudo "):
        return False  # Not auto-denied, but will be caught by ask_user policy
    return False


def run_shell(command: str, working_directory: str = ".") -> str:
    """
    Execute a shell command and return its output.

    This is the ONLY function in the entire codebase that runs subprocess.
    It is registered as a custom tool with the Antigravity Agent.

    Parameters
    ----------
    command : str
        The shell command to execute.
    working_directory : str
        The directory to run the command in. Defaults to current directory.

    Returns
    -------
    str
        Combined stdout and stderr output, or an error message.
    """
    global _last_stderr

    if _config is None:
        return "ERROR: FRIDAY shell not initialized. Config not loaded."

    # ── Policy gate: deny destructive commands ──
    if _is_command_denied(command):
        msg = f"DENIED: Command '{command}' matches a destructive pattern and was blocked."
        logger.warning(msg)
        log_tool_call("run_shell", command, msg, success=False)
        return msg

    start = time.monotonic()

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=working_directory,
            env=None,  # inherit current env
        )

        stdout = result.stdout.strip()
        stderr = result.stderr.strip()
        _last_stderr = stderr

        duration_ms = (time.monotonic() - start) * 1000

        if result.returncode == 0:
            output = stdout if stdout else "(command completed successfully with no output)"
            log_tool_call("run_shell", command, output, success=True, duration_ms=duration_ms)
            # Include stderr if present even on success (warnings etc.)
            if stderr:
                output += f"\n\n[stderr]:\n{stderr}"
            return output
        else:
            output = f"Command failed (exit code {result.returncode})"
            if stdout:
                output += f"\n\n[stdout]:\n{stdout}"
            if stderr:
                output += f"\n\n[stderr]:\n{stderr}"
            log_tool_call("run_shell", command, output, success=False, duration_ms=duration_ms)
            return output

    except subprocess.TimeoutExpired:
        msg = f"Command timed out after 120 seconds: {command}"
        log_tool_call("run_shell", command, msg, success=False)
        _last_stderr = msg
        return msg
    except Exception as e:
        msg = f"Failed to execute command: {e}"
        log_tool_call("run_shell", command, msg, success=False)
        _last_stderr = str(e)
        return msg
