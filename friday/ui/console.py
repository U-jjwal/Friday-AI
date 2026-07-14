"""
Rich-based CLI rendering — spinners, panels, syntax highlighting, and
the main banner / prompt.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from rich.console import Console, Group
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.rule import Rule
from rich.text import Text

from friday.ui.formatting import format_command, format_tool_result
from friday.utils.logger import get_console

if TYPE_CHECKING:
    from friday.utils.os_detect import OSInfo


def print_banner(os_info: OSInfo) -> None:
    """Display FRIDAY startup banner with detected OS info."""
    console = get_console()

    banner_text = Text()
    banner_text.append("  ███████╗██████╗ ██╗██████╗  █████╗ ██╗   ██╗\n", style="bold #7C3AED")
    banner_text.append("  ██╔════╝██╔══██╗██║██╔══██╗██╔══██╗╚██╗ ██╔╝\n", style="bold #7C3AED")
    banner_text.append("  █████╗  ██████╔╝██║██║  ██║███████║ ╚████╔╝ \n", style="bold #8B5CF6")
    banner_text.append("  ██╔══╝  ██╔══██╗██║██║  ██║██╔══██║  ╚██╔╝  \n", style="bold #8B5CF6")
    banner_text.append("  ██║     ██║  ██║██║██████╔╝██║  ██║   ██║   \n", style="bold #A78BFA")
    banner_text.append("  ╚═╝     ╚═╝  ╚═╝╚═╝╚═════╝ ╚═╝  ╚═╝   ╚═╝   \n", style="bold #A78BFA")

    console.print(
        Panel(
            Group(
                banner_text,
                Text(
                    "  Terminal-native AI Developer Agent\n",
                    style="italic bright_white",
                    justify="center",
                ),
                Text(
                    f"  ⦿ {os_info.summary()}\n",
                    style="dim",
                ),
            ),
            border_style="#7C3AED",
            padding=(0, 2),
        )
    )
    console.print()


def print_welcome() -> None:
    """Print welcome message with usage hints."""
    console = get_console()
    console.print(
        Panel(
            "[bright_white]Type a natural-language command and press Enter.\n"
            "Examples:[/]\n\n"
            '  [cyan]"What files are in this directory?"[/]\n'
            '  [cyan]"Scaffold a React app with Tailwind"[/]\n'
            '  [cyan]"Open this project in VS Code"[/]\n'
            '  [cyan]"Fix the error in server.js"[/]\n\n'
            "[dim]Type [bold]exit[/bold] or [bold]quit[/bold] to leave. "
            "Press Ctrl+C to interrupt.[/dim]",
            title="[bold bright_white]👋 Welcome[/]",
            border_style="#6D28D9",
            padding=(1, 2),
        )
    )
    console.print()


def get_user_input() -> str:
    """Prompt the user and return their input."""
    console = get_console()
    try:
        console.print()
        return console.input("[bold #7C3AED]friday ➜ [/]").strip()
    except (EOFError, KeyboardInterrupt):
        console.print("\n[dim]Goodbye! 👋[/dim]")
        sys.exit(0)


def print_thinking() -> None:
    """Show a thinking indicator."""
    get_console().print("[dim]🤔 Thinking...[/dim]")


def print_streaming_token(token: str) -> None:
    """Write a single streaming token to stdout (no newline flush)."""
    sys.stdout.write(token)
    sys.stdout.flush()


def print_agent_response(text: str) -> None:
    """Render the full agent response as Markdown."""
    console = get_console()
    console.print()
    console.print(
        Panel(
            Markdown(text),
            title="[bold #A78BFA]🤖 FRIDAY[/]",
            border_style="#6D28D9",
            padding=(1, 2),
        )
    )

def build_response(result: str, source: str = "LLM", user_input: str = None) -> str:
    """
    Constructs a safe user-facing response string, verifying success/failure
    and checking for raw unparsed JSON model outputs to prevent leaking syntax.
    Logs the interaction to the memory store if user_input is provided.
    """
    result = str(result).strip()
    
    # 1. Detect raw JSON function call leakage
    if result.startswith('{"name":') or result.startswith('```json') or '"tool_calls"' in result:
        res = f"⚠️ Received unparsed data from {source}. (The model failed to format its response properly)."
        if user_input:
            from friday.agent.memory import log_interaction
            log_interaction(user_input, f"Raw JSON leak from {source}", False)
        return res
        
    # 2. Handle Tool Execution Results
    if source not in ("LLM", "Gemini", "Groq", "Local Model"):
        # If it's a known failure string
        lower_res = result.lower()
        if lower_res.startswith("couldn't") or lower_res.startswith("failed") or lower_res.startswith("error"):
            if user_input:
                from friday.agent.memory import log_interaction
                log_interaction(user_input, f"Executed {source} -> {result}", False)
            return f"❌ {source} failed: {result}"
            
        if user_input:
            from friday.agent.memory import log_interaction
            log_interaction(user_input, f"Executed {source} -> {result}", True)
        return f"✅ Executed `{source}`: {result}"
        
    # 3. Standard LLM Response
    if user_input:
        from friday.agent.memory import log_interaction
        log_interaction(user_input, f"{source} response", True)
        
    if source != "LLM":
        return f"*[{source} fallback]*\n\n{result}"
    return result


def print_error(message: str) -> None:
    """Display an error message."""
    get_console().print(f"[error]❌ {message}[/error]")


def print_success(message: str) -> None:
    """Display a success message."""
    get_console().print(f"[success]✅ {message}[/success]")


def print_warning(message: str) -> None:
    """Display a warning."""
    get_console().print(f"[warning]⚠️  {message}[/warning]")


def print_separator() -> None:
    """Print a visual separator."""
    get_console().print(Rule(style="#3B0764"))


def ask_confirmation(prompt: str) -> bool:
    """Ask user for yes/no confirmation."""
    console = get_console()
    answer = console.input(f"[bold yellow]⚠️  {prompt} [y/N]: [/]").strip().lower()
    return answer in ("y", "yes")
