"""
Formatting helpers for pretty tool-call and diff output.
"""

from __future__ import annotations

from rich.panel import Panel
from rich.syntax import Syntax
from rich.text import Text


def format_command(cmd: str) -> Panel:
    """Render a shell command inside a styled panel."""
    return Panel(
        Syntax(cmd, "bash", theme="monokai", line_numbers=False),
        title="[bold bright_blue]⚡ Command[/]",
        border_style="bright_blue",
        padding=(0, 1),
    )


def format_file_content(path: str, content: str, lexer: str = "text") -> Panel:
    """Render file content with syntax highlighting."""
    return Panel(
        Syntax(content, lexer, theme="monokai", line_numbers=True),
        title=f"[bold cyan]📄 {path}[/]",
        border_style="cyan",
        padding=(0, 1),
    )


def format_diff(before: str, after: str) -> Panel:
    """Render a simple before/after diff."""
    diff_text = Text()
    for line in before.splitlines():
        diff_text.append(f"- {line}\n", style="red")
    for line in after.splitlines():
        diff_text.append(f"+ {line}\n", style="green")
    return Panel(
        diff_text,
        title="[bold yellow]📝 Diff[/]",
        border_style="yellow",
        padding=(0, 1),
    )


def format_tool_result(tool_name: str, output: str, success: bool) -> Panel:
    """Render a tool execution result."""
    style = "green" if success else "red"
    icon = "✓" if success else "✗"
    return Panel(
        Text(output[:2000] or "(empty output)", style="white"),
        title=f"[bold {style}]{icon} {tool_name}[/]",
        border_style=style,
        padding=(0, 1),
    )


def truncate(text: str, max_len: int = 500) -> str:
    """Truncate text with ellipsis."""
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."
