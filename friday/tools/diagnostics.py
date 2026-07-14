"""
diagnostics.py — Read last terminal error, propose & apply fixes.

Captures the last command's stderr output and feeds it back to the agent
so it can diagnose and fix the issue.
"""

from __future__ import annotations

import logging

from friday.tools.filesystem import read_file
from friday.tools.shell import get_last_stderr, run_shell
from friday.utils.logger import log_tool_call

logger = logging.getLogger("friday")


def get_last_error() -> str:
    """
    Retrieve the stderr output from the last shell command.

    Returns
    -------
    str
        The last stderr output, or a message indicating no errors.
    """
    stderr = get_last_stderr()
    if not stderr:
        return "No errors recorded from the last command."
    log_tool_call("get_last_error", None, f"{len(stderr)} chars", success=True)
    return f"Last command stderr:\n\n{stderr}"


def read_file_for_diagnosis(file_path: str) -> str:
    """
    Read a source file so the agent can examine it alongside an error message.

    Parameters
    ----------
    file_path : str
        Path to the source file to read.

    Returns
    -------
    str
        File contents with line numbers for easy reference.
    """
    content = read_file(file_path)
    if content.startswith("File not found") or content.startswith("Failed"):
        return content

    # Add line numbers for easier diagnosis
    lines = content.splitlines()
    numbered = "\n".join(f"{i + 1:4d} | {line}" for i, line in enumerate(lines))
    return f"File: {file_path}\n{'─' * 60}\n{numbered}"


def apply_fix(file_path: str, original: str, replacement: str) -> str:
    """
    Apply a patch to a file by replacing an exact substring.

    Parameters
    ----------
    file_path : str
        Path to the file to patch.
    original : str
        The exact text to find and replace.
    replacement : str
        The text to replace it with.

    Returns
    -------
    str
        Success or error message.
    """
    try:
        content = read_file(file_path)
        if content.startswith("File not found") or content.startswith("Failed"):
            return content

        if original not in content:
            msg = f"Could not find the target text in {file_path}. No changes made."
            log_tool_call("apply_fix", file_path, msg, success=False)
            return msg

        count = content.count(original)
        new_content = content.replace(original, replacement, 1)

        from friday.tools.filesystem import write_file
        result = write_file(file_path, new_content)

        msg = f"Applied fix to {file_path} (replaced 1 of {count} occurrences)"
        log_tool_call("apply_fix", file_path, msg, success=True)
        return msg
    except Exception as e:
        msg = f"Failed to apply fix to {file_path}: {e}"
        log_tool_call("apply_fix", file_path, msg, success=False)
        return msg


def rerun_command(command: str, working_directory: str = ".") -> str:
    """
    Re-run a command after applying a fix, to verify the fix worked.

    Parameters
    ----------
    command : str
        The command to re-run.
    working_directory : str
        Directory to run in.

    Returns
    -------
    str
        Command output.
    """
    result = run_shell(command, working_directory)
    log_tool_call("rerun_command", command, result, success="failed" not in result.lower())
    return result
