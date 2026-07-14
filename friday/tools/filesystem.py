"""
filesystem.py — File and directory management tools.

All file operations are exposed as agent-callable tools.
"""

from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path

from friday.utils.logger import log_tool_call

logger = logging.getLogger("friday")


def create_file(file_path: str, content: str = "") -> str:
    """
    Create a file with the given content. Creates parent directories as needed.

    Parameters
    ----------
    file_path : str
        Absolute or relative path to the file to create.
    content : str
        Content to write into the file.

    Returns
    -------
    str
        Success or error message.
    """
    try:
        path = Path(file_path).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        msg = f"Created file: {path} ({len(content)} bytes)"
        log_tool_call("create_file", file_path, msg, success=True)
        return msg
    except Exception as e:
        msg = f"Failed to create file {file_path}: {e}"
        log_tool_call("create_file", file_path, msg, success=False)
        return msg


def read_file(file_path: str) -> str:
    """
    Read and return the contents of a file.

    Parameters
    ----------
    file_path : str
        Path to the file to read.

    Returns
    -------
    str
        File contents, or an error message.
    """
    try:
        path = Path(file_path).resolve()
        if not path.exists():
            msg = f"File not found: {path}"
            log_tool_call("read_file", file_path, msg, success=False)
            return msg
        if not path.is_file():
            msg = f"Not a file: {path}"
            log_tool_call("read_file", file_path, msg, success=False)
            return msg

        content = path.read_text(encoding="utf-8", errors="replace")
        log_tool_call("read_file", file_path, f"Read {len(content)} bytes", success=True)
        return content
    except Exception as e:
        msg = f"Failed to read file {file_path}: {e}"
        log_tool_call("read_file", file_path, msg, success=False)
        return msg


def write_file(file_path: str, content: str) -> str:
    """
    Write content to a file, overwriting if it exists. Creates parent dirs as needed.

    Parameters
    ----------
    file_path : str
        Path to the file.
    content : str
        Content to write.

    Returns
    -------
    str
        Success or error message.
    """
    try:
        path = Path(file_path).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        msg = f"Wrote {len(content)} bytes to {path}"
        log_tool_call("write_file", file_path, msg, success=True)
        return msg
    except Exception as e:
        msg = f"Failed to write file {file_path}: {e}"
        log_tool_call("write_file", file_path, msg, success=False)
        return msg


def delete_file(file_path: str) -> str:
    """
    Delete a file.

    Parameters
    ----------
    file_path : str
        Path to the file to delete.

    Returns
    -------
    str
        Success or error message.
    """
    try:
        path = Path(file_path).resolve()
        if not path.exists():
            msg = f"File not found: {path}"
            log_tool_call("delete_file", file_path, msg, success=False)
            return msg
        path.unlink()
        msg = f"Deleted file: {path}"
        log_tool_call("delete_file", file_path, msg, success=True)
        return msg
    except Exception as e:
        msg = f"Failed to delete file {file_path}: {e}"
        log_tool_call("delete_file", file_path, msg, success=False)
        return msg


def create_directory(dir_path: str) -> str:
    """
    Create a directory (and all parent directories).

    Parameters
    ----------
    dir_path : str
        Path to the directory to create.

    Returns
    -------
    str
        Success or error message.
    """
    try:
        path = Path(dir_path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        msg = f"Created directory: {path}"
        log_tool_call("create_directory", dir_path, msg, success=True)
        return msg
    except Exception as e:
        msg = f"Failed to create directory {dir_path}: {e}"
        log_tool_call("create_directory", dir_path, msg, success=False)
        return msg


def init_repo(repo_name: str, github_url: str = None) -> str:
    """
    Initialize a new local git repository, optionally linking to a remote URL.
    Creates the directory if it doesn't exist.
    """
    try:
        path = Path(repo_name).resolve()
        path.mkdir(parents=True, exist_ok=True)
        
        from friday.tools.shell import run_shell
        cmd = f"cd '{path}' && git init"
        if github_url:
            cmd += f" && git remote add origin '{github_url}'"
            
        result = run_shell(cmd)
        if "error" in result.lower() or "fatal" in result.lower():
            log_tool_call("init_repo", repo_name, result, success=False)
            return f"Failed to init repo '{repo_name}': {result}"
            
        log_tool_call("init_repo", repo_name, result, success=True)
        return f"Initialized git repository at {path}"
    except Exception as e:
        msg = f"Failed to initialize repository {repo_name}: {e}"
        log_tool_call("init_repo", repo_name, msg, success=False)
        return msg


def delete_directory(dir_path: str) -> str:
    """
    Delete a directory and all its contents.

    Parameters
    ----------
    dir_path : str
        Path to the directory to delete.

    Returns
    -------
    str
        Success or error message.
    """
    try:
        path = Path(dir_path).resolve()
        if not path.exists():
            msg = f"Directory not found: {path}"
            log_tool_call("delete_directory", dir_path, msg, success=False)
            return msg

        # Safety: refuse to delete root or home
        if str(path) in ("/", os.path.expanduser("~")):
            msg = f"REFUSED to delete critical path: {path}"
            log_tool_call("delete_directory", dir_path, msg, success=False)
            return msg

        shutil.rmtree(path)
        msg = f"Deleted directory: {path}"
        log_tool_call("delete_directory", dir_path, msg, success=True)
        return msg
    except Exception as e:
        msg = f"Failed to delete directory {dir_path}: {e}"
        log_tool_call("delete_directory", dir_path, msg, success=False)
        return msg


def list_directory(dir_path: str = ".") -> str:
    """
    List the contents of a directory.

    Parameters
    ----------
    dir_path : str
        Path to the directory. Defaults to current directory.

    Returns
    -------
    str
        Formatted directory listing, or an error message.
    """
    try:
        path = Path(dir_path).resolve()
        if not path.exists():
            msg = f"Directory not found: {path}"
            log_tool_call("list_directory", dir_path, msg, success=False)
            return msg
        if not path.is_dir():
            msg = f"Not a directory: {path}"
            log_tool_call("list_directory", dir_path, msg, success=False)
            return msg

        entries = sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        lines: list[str] = [f"Contents of {path}:\n"]
        for entry in entries:
            prefix = "📁" if entry.is_dir() else "📄"
            size = ""
            if entry.is_file():
                try:
                    size = f"  ({entry.stat().st_size:,} bytes)"
                except OSError:
                    size = ""
            lines.append(f"  {prefix} {entry.name}{size}")

        result = "\n".join(lines)
        log_tool_call("list_directory", dir_path, f"{len(entries)} entries", success=True)
        return result
    except Exception as e:
        msg = f"Failed to list directory {dir_path}: {e}"
        log_tool_call("list_directory", dir_path, msg, success=False)
        return msg


def find_folder(folder_name: str, search_roots: list[str]) -> str | None:
    """
    Recursively search for a folder by name across the given search roots.
    Returns the absolute path if found, or None.
    """
    folder_name_lower = folder_name.lower().strip()
    
    for root_dir in search_roots:
        root_path = Path(os.path.expanduser(root_dir)).resolve()
        if not root_path.exists():
            continue
            
        if root_path.name.lower() == folder_name_lower:
            return str(root_path)
            
        for root, dirs, _ in os.walk(root_path):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('node_modules', 'venv', '__pycache__')]
            for d in dirs:
                if d.lower() == folder_name_lower:
                    return os.path.join(root, d)
                    
    return None
