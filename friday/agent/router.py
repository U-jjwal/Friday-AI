"""
router.py — Intent router for bypassing the LLM on deterministic commands.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass
class RouterAction:
    """Represents a matched command intended to bypass the LLM."""
    tool_name: str
    tool_func: Callable[..., Any]
    kwargs: dict[str, Any]


class IntentRouter:
    """Matches deterministic commands using regex/keywords."""

    def __init__(self) -> None:
        from friday.tools import apps, filesystem, shell
        self.apps = apps
        self.fs = filesystem
        self.shell = shell

    def match(self, text: str) -> Optional[RouterAction]:
        """
        Check if the text matches a deterministic command pattern.
        Returns a RouterAction if matched, else None.
        """
        text = text.strip()
        lower_text = text.lower()

        # 0. Fast-path Web Search
        # e.g., "search on google <query>", "google <query>", "search for <query>"
        match = re.match(r"^(?:search\s+on\s+google|google|search\s+for)\s+(.+)$", lower_text)
        if match:
            from friday.tools.web_search import web_search
            # The query might contain the original casing which is better for search
            # We extract it from the original text using the match length
            prefix_len = len(lower_text) - len(match.group(1))
            query = text[prefix_len:].strip()
            return RouterAction(
                tool_name="synthesize_search",
                tool_func=web_search,
                kwargs={"query": query},
            )

        # 1. Open + search on platform
        # e.g., "search youtube for python tutorials" or "open google and search for python"
        match = re.match(r"^(?:search|open)\s+(youtube|google)(?:\s+(?:for|and search))?\s+(.+)$", lower_text)
        if match:
            platform = match.group(1)
            query = text[match.end(1):].replace("for", "", 1).strip()
            if query.startswith("and search"):
                query = query[10:].strip()
            if query.startswith("for"):
                query = query[3:].strip()
            return RouterAction(
                tool_name="open_url_search",
                tool_func=self.apps.open_url_search,
                kwargs={"platform": platform, "query": query},
            )

        # 1.5 Open platform directly (no search query)
        match = re.match(r"^(?:open|launch)\s+(youtube|google)$", lower_text)
        if match:
            platform = match.group(1)
            url = f"https://www.{platform}.com"
            return RouterAction(
                tool_name="open_url",
                tool_func=self.apps.open_url,
                kwargs={"url": url},
            )

        # 1.6 Open a folder
        # e.g., "open src folder", "open folder src", "open downloads folder on laptop"
        folder_match = re.search(r"(?:open|launch)\s+(.+?)\s+(?:folder|directory|dir)", lower_text)
        if not folder_match:
            folder_match = re.search(r"(?:open|launch)\s+(?:folder|directory|dir)\s+(.+)", lower_text)
            
        if folder_match:
            folder_name = folder_match.group(1).strip()
            
            # Strip common filler words
            if folder_name.startswith("the "):
                folder_name = folder_name[4:].strip()
            if folder_name.startswith("my "):
                folder_name = folder_name[3:].strip()
            
            # Strip trailing target clauses from the extracted folder name
            folder_name = re.sub(r"\s+in\s+(?:vscode|vs\s*code|ide|code|antigravity).*$", "", folder_name, flags=re.IGNORECASE).strip()
            # Strip trailing filler clauses like "on laptop"
            folder_name = re.sub(r"\s+on\s+(?:my\s+)?(?:laptop|device|computer|pc|machine).*$", "", folder_name, flags=re.IGNORECASE).strip()
            
            # Target Branching based on original sentence
            if re.search(r"\b(?:vscode|vs\s*code|ide|code)\b", lower_text):
                return RouterAction(
                    tool_name="open_folder_in_ide",
                    tool_func=self.apps.open_folder_in_ide,
                    kwargs={"folder_name": folder_name},
                )
            elif "antigravity" in lower_text:
                return RouterAction(
                    tool_name="open_folder_in_antigravity",
                    tool_func=self.apps.open_folder_in_antigravity,
                    kwargs={"folder_name": folder_name},
                )
            else:
                return RouterAction(
                    tool_name="open_folder",
                    tool_func=self.apps.open_folder,
                    kwargs={"folder_name": folder_name},
                )

        # 2. Open an application
        # e.g., "open spotify" or "launch firefox"
        match = re.match(r"^(?:open|launch)\s+([a-zA-Z0-9\-\_]+)$", lower_text)
        if match:
            app_name = match.group(1)
            if app_name not in ("youtube", "google"):
                return RouterAction(
                    tool_name="open_app",
                    tool_func=self.apps.open_app,
                    kwargs={"app_name": app_name},
                )

        # 2.5 Close an application
        # e.g., "close spotify" or "quit firefox"
        match = re.match(r"^(?:close|quit|kill|exit)\s+([a-zA-Z0-9\-\_]+)$", lower_text)
        if match:
            app_name = match.group(1)
            return RouterAction(
                tool_name="close_app",
                tool_func=self.apps.close_app,
                kwargs={"app_name": app_name},
            )

        # 3. Open folder in IDE
        # e.g., "open this in ide", "open in code"
        if re.match(r"^(?:open\s+(?:this\s+)?(?:folder\s+|project\s+)?in\s+(?:ide|vscode|code))$", lower_text):
            return RouterAction(
                tool_name="open_in_ide",
                tool_func=self.apps.open_in_ide,
                kwargs={"project_path": "."},
            )

        # 4. Create folder
        # e.g., "create a folder src" or "make directory src"
        match = re.match(r"^(?:create|make)\s+(?:a\s+)?(?:folder|directory|dir)\s+([a-zA-Z0-9\-\_\./]+)$", lower_text)
        if match:
            return RouterAction(
                tool_name="create_directory",
                tool_func=self.fs.create_directory,
                kwargs={"dir_path": match.group(1)},
            )
            
        # 4.5 Init Repo
        # e.g. "create a repo X" or "make a repo X"
        match = re.match(r"^(?:create|make|init(?:ialize)?)\s+(?:a\s+)?(?:repo|repository)\s+([a-zA-Z0-9\-\_\./]+)(?:\s+(?:with\s+remote|at|from)\s+(https?://[^\s]+))?$", lower_text)
        if match:
            repo_name = match.group(1)
            github_url = match.group(2) if match.lastindex >= 2 else None
            return RouterAction(
                tool_name="init_repo",
                tool_func=self.fs.init_repo,
                kwargs={"repo_name": repo_name, "github_url": github_url},
            )

        # 5. Delete folder
        # e.g., "delete folder src" or "remove directory src"
        match = re.match(r"^(?:delete|remove|rm)\s+(?:folder|directory|dir)\s+([a-zA-Z0-9\-\_\./]+)$", lower_text)
        if match:
            return RouterAction(
                tool_name="delete_directory",
                tool_func=self.fs.delete_directory,
                kwargs={"path": match.group(1)},
            )
            
        # 6. Run a known simple script (e.g. npm run dev, python main.py)
        # Avoid passing complex pipes or chained commands to the router
        if lower_text.startswith("run "):
            cmd = text[4:].strip()
            # If it looks like a safe, simple command without pipes/redirects
            if cmd and not any(c in cmd for c in ["|", ">", "<", "&", ";"]):
                return RouterAction(
                    tool_name="run_shell",
                    tool_func=self.shell.run_shell,
                    kwargs={"command": cmd},
                )

        return None
