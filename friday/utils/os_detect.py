"""
OS detection — single source of truth for platform-specific behaviour.

This module is imported early by config.py and injected into the agent's
system instructions so that every generated command uses the right syntax.
"""

from __future__ import annotations

import platform
import shutil
from dataclasses import dataclass, field
from typing import Literal

OSName = Literal["linux", "darwin", "unsupported"]


@dataclass(frozen=True, slots=True)
class OSInfo:
    """Immutable snapshot of the host operating system."""

    name: OSName
    version: str
    arch: str
    shell: str
    open_command: str          # xdg-open (linux) or open (darwin)
    ide_command: str           # detected IDE binary name
    available_shells: list[str] = field(default_factory=list)

    @property
    def is_linux(self) -> bool:
        return self.name == "linux"

    @property
    def is_macos(self) -> bool:
        return self.name == "darwin"

    def summary(self) -> str:
        """Human-readable one-liner for logs and system instructions."""
        return (
            f"OS={self.name} | version={self.version} | arch={self.arch} | "
            f"shell={self.shell} | open_cmd={self.open_command} | ide={self.ide_command}"
        )

    def agent_instruction_block(self) -> str:
        """Return a Markdown block for injection into the agent's system prompt."""
        return (
            f"## Host Environment\n"
            f"- **Operating System:** {self.name} {self.version}\n"
            f"- **Architecture:** {self.arch}\n"
            f"- **Default Shell:** {self.shell}\n"
            f"- **Open command:** `{self.open_command}` (use this to open URLs/files in default app)\n"
            f"- **IDE command:** `{self.ide_command}` (use this to open projects in the IDE)\n"
            f"- **Available shells:** {', '.join(self.available_shells) or 'unknown'}\n"
            f"\nAlways use the commands listed above. Never assume a macOS command on Linux "
            f"or vice-versa.\n"
        )


def _detect_shell() -> str:
    """Return the best available shell path."""
    import os

    env_shell = os.environ.get("SHELL", "")
    if env_shell:
        return env_shell
    for candidate in ("/bin/bash", "/bin/zsh", "/bin/sh"):
        if shutil.which(candidate):
            return candidate
    return "/bin/sh"


def _detect_available_shells() -> list[str]:
    """List shells present on the system."""
    shells: list[str] = []
    for name in ("bash", "zsh", "fish", "sh"):
        if shutil.which(name):
            shells.append(name)
    return shells


def _detect_ide() -> str:
    """Return the first detected IDE CLI binary."""
    for candidate in ("code", "codium", "cursor", "subl", "nvim", "vim"):
        if shutil.which(candidate):
            return candidate
    return "code"  # sensible default even if not installed yet


def detect_os() -> OSInfo:
    """
    Detect the host OS and return an immutable OSInfo object.

    Raises
    ------
    SystemExit
        If the platform is neither Linux nor macOS (e.g. Windows).
    """
    system = platform.system().lower()

    if system not in ("linux", "darwin"):
        raise SystemExit(
            f"FRIDAY only supports Linux and macOS. Detected: {platform.system()}"
        )

    return OSInfo(
        name=system,  # type: ignore[arg-type]
        version=platform.version(),
        arch=platform.machine(),
        shell=_detect_shell(),
        open_command="xdg-open" if system == "linux" else "open",
        ide_command=_detect_ide(),
        available_shells=_detect_available_shells(),
    )
