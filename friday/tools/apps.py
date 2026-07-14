"""
apps.py — Open applications, URLs, and IDEs with OS-aware dispatch.

Uses the OSInfo from config to pick the right command for the current platform.
"""

from __future__ import annotations

import logging

from friday.config import FridayConfig
from friday.tools.shell import run_shell
from friday.utils.logger import log_tool_call

logger = logging.getLogger("friday")

# Module-level config reference, set at startup
_config: FridayConfig | None = None


def set_config(config: FridayConfig) -> None:
    """Inject the global config (called once at startup from core.py)."""
    global _config
    _config = config


def open_url(url: str) -> str:
    """
    Open a URL in the default browser.

    Parameters
    ----------
    url : str
        The URL to open.

    Returns
    -------
    str
        Success or error message.
    """
    if _config is None:
        return "ERROR: FRIDAY apps module not initialized."

    cmd = f"{_config.os_info.open_command} '{url}'"
    result = run_shell(cmd)
    log_tool_call("open_url", url, result, success="failed" not in result.lower())
    return f"Opened URL: {url}"


def open_url_search(platform: str, query: str) -> str:
    """
    Opens a browser tab showing search results — does NOT read or answer anything. Only use when the user explicitly asks to open a browser/website.
    Builds a search URL for a given platform and opens it.

    Parameters
    ----------
    platform : str
        The platform to search on ('youtube', 'google').
    query : str
        The search query.

    Returns
    -------
    str
        Success or error message.
    """
    import urllib.parse
    platform = platform.lower().strip()
    encoded_query = urllib.parse.quote_plus(query)

    if platform == "youtube":
        url = f"https://www.youtube.com/results?search_query={encoded_query}"
    elif platform == "google":
        url = f"https://www.google.com/search?q={encoded_query}"
    else:
        # Default to Google if platform is unknown
        url = f"https://www.google.com/search?q={encoded_query}"

    return open_url(url)


def open_app(app_name: str) -> str:
    """
    Open / launch an application by name.

    Parameters
    ----------
    app_name : str
        Application name (e.g., 'firefox', 'slack', 'spotify').

    Returns
    -------
    str
        Success or error message.
    """
    if _config is None:
        return "ERROR: FRIDAY apps module not initialized."

    os_info = _config.os_info

    if os_info.is_macos:
        cmd = f"open -a '{app_name}'"
    else:
        # Linux: try launching directly
        cmd = f"nohup {app_name} &>/dev/null &"

    result = run_shell(cmd)
    log_tool_call("open_app", app_name, result, success="failed" not in result.lower())
    return f"Launched application: {app_name}"


def close_app(app_name: str) -> str:
    """
    Close an application and all its associated windows.
    Returns success or explicit failure strings based on the command exit code.
    """
    if _config is None:
        return "ERROR: FRIDAY apps module not initialized."

    if _config.os_info.is_macos:
        cmd = f"osascript -e 'quit app \"{app_name}\"'"
    else:
        # Linux: kill process matching name
        cmd = f"pkill -f '{app_name}'"

    # Use run_shell to capture any stderr/failure
    from friday.tools.shell import run_shell
    result = run_shell(cmd)
    
    # run_shell usually returns the stdout/stderr or success string
    lower_res = result.lower()
    if "error" in lower_res or "no process found" in lower_res or "failed" in lower_res or "not found" in lower_res:
        log_tool_call("close_app", app_name, result, success=False)
        return f"Couldn't close '{app_name}' — {result.strip()}"
        
    log_tool_call("close_app", app_name, result, success=True)
    return f"Closed application: {app_name}"


def open_in_ide(project_path: str = ".") -> str:
    """
    Open a project directory in the detected IDE.

    Parameters
    ----------
    project_path : str
        Path to the project directory. Defaults to current directory.

    Returns
    -------
    str
        Success or error message.
    """
    if _config is None:
        return "ERROR: FRIDAY apps module not initialized."

    ide = _config.os_info.ide_command
    cmd = f"{ide} '{project_path}'"
    result = run_shell(cmd)
    log_tool_call("open_in_ide", project_path, result, success="failed" not in result.lower())
    return f"Opened '{project_path}' in {ide}"


def open_folder(folder_name: str) -> str:
    """
    Finds a folder by name across common workspaces and opens it in the file manager.
    Returns a success or explicit error message.
    """
    from friday.tools.filesystem import find_folder
    
    # Define common roots to search
    search_roots = ["~/Projects", "~/Documents", "~/Downloads", "~/Desktop", "~"]
    
    found_path = find_folder(folder_name, search_roots)
    if not found_path:
        return f"Couldn't open '{folder_name}' — no matching folder found"
        
    # Delegate to open_url which handles OS-specific 'open' or 'xdg-open'
    return open_url(found_path)


def open_folder_in_ide(folder_name: str) -> str:
    """Finds a folder by name and opens it in the default IDE."""
    from friday.tools.filesystem import find_folder
    
    # If the user literally just says "this folder"
    if folder_name.lower() in ("this", "this folder", "."):
        return open_in_ide(".")
        
    search_roots = ["~/Projects", "~/Documents", "~/Downloads", "~/Desktop", "~"]
    found_path = find_folder(folder_name, search_roots)
    if not found_path:
        return f"Couldn't open '{folder_name}' in IDE — no matching folder found"
        
    return open_in_ide(found_path)


def open_folder_in_antigravity(folder_name: str) -> str:
    """Finds a folder by name and opens it in Antigravity."""
    from friday.tools.filesystem import find_folder
    
    if folder_name.lower() in ("this", "this folder", "."):
        found_path = "."
    else:
        search_roots = ["~/Projects", "~/Documents", "~/Downloads", "~/Desktop", "~"]
        found_path = find_folder(folder_name, search_roots)
        if not found_path:
            return f"Couldn't open '{folder_name}' in Antigravity — no matching folder found"
        
    cmd = f"nohup antigravity '{found_path}' &>/dev/null &"
    result = run_shell(cmd)
    log_tool_call("open_in_antigravity", found_path, result, success="failed" not in result.lower())
    return f"Opened '{folder_name}' in Antigravity"
