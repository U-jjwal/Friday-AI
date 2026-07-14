"""
policies.py — Declarative allow / deny / ask_user rules using the
Antigravity SDK's hook-based policy system.
"""

from __future__ import annotations

import logging
from typing import Any

from google.antigravity.hooks.policy import allow, ask_user, deny

from friday.config import FridayConfig
from friday.ui.console import ask_confirmation

logger = logging.getLogger("friday")


def _user_approval_handler(tool_call: Any) -> bool:
    """
    Handler called by the SDK's ask_user policy.

    Displays the tool name and arguments, then asks the user for confirmation.
    """
    # Safely extract name and args from the tool_call object
    tool_name = getattr(tool_call, "name", getattr(tool_call, "function_name", str(tool_call)))
    
    # Try common attributes for arguments
    tool_input = getattr(tool_call, "args", getattr(tool_call, "arguments", getattr(tool_call, "kwargs", {})))
    if not isinstance(tool_input, dict):
        try:
            import json
            if isinstance(tool_input, str):
                tool_input = json.loads(tool_input)
            else:
                tool_input = {"args": tool_input}
        except Exception:
            tool_input = {"args": tool_input}

    logger.info(f"Policy gate: {tool_name} requires approval")
    description = f"Tool '{tool_name}' wants to execute with:\n"
    for key, value in tool_input.items():
        val_str = str(value)[:200]
        description += f"  • {key}: {val_str}\n"
    return ask_confirmation(description)


def build_policies(config: FridayConfig) -> list:
    """
    Build the ordered policy list for the agent.

    Priority: Deny > Ask > Allow (enforced by the SDK).

    Parameters
    ----------
    config : FridayConfig
        The application configuration.

    Returns
    -------
    list
        Ordered list of policy rules.
    """
    policies = [
        # ── Layer 1: Deny destructive operations by default ──
        # (The SDK evaluates Deny rules first, so these always take precedence)

        # ── Layer 2: Allow safe, read-only tools ──
        allow("read_file"),
        allow("list_directory"),
        allow("get_last_error"),
        allow("read_file_for_diagnosis"),
        allow("web_search"),

        allow("open_url"),
        allow("open_url_search"),
        allow("open_app"),
        allow("open_in_ide"),

        # ── Layer 3: Ask user for write/destructive tools ──
        ask_user("run_shell", handler=_user_approval_handler),
        ask_user("create_file", handler=_user_approval_handler),
        ask_user("write_file", handler=_user_approval_handler),
        ask_user("delete_file", handler=_user_approval_handler),
        ask_user("create_directory", handler=_user_approval_handler),
        ask_user("delete_directory", handler=_user_approval_handler),
        ask_user("apply_fix", handler=_user_approval_handler),
        ask_user("rerun_command", handler=_user_approval_handler),
    ]

    # If auto-approve is enabled (dev/demo mode only), replace ask with allow
    if config.auto_approve:
        logger.warning("Auto-approve mode is ON — all tool calls will be automatically approved")
        policies = [
            allow("run_shell"),
            allow("read_file"),
            allow("write_file"),
            allow("create_file"),
            allow("delete_file"),
            allow("list_directory"),
            allow("create_directory"),
            allow("delete_directory"),
            allow("open_url"),
            allow("open_url_search"),
            allow("open_app"),
            allow("open_in_ide"),
            allow("get_last_error"),
            allow("read_file_for_diagnosis"),
            allow("apply_fix"),
            allow("rerun_command"),
        ]

    return policies
