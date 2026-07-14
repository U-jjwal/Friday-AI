"""
Configuration loader — reads .env and exposes typed settings.

All tunable values live here or in the .env file, never inline in logic.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from friday.utils.os_detect import OSInfo, detect_os

# Load .env from project root (or wherever the user runs FRIDAY)
load_dotenv()


@dataclass(frozen=True, slots=True)
class FridayConfig:
    """Immutable application configuration."""

    # ── API Keys ──
    gemini_api_key: str
    groq_api_key: str

    # ── Model ──
    model: str
    groq_model: str

    # ── Logging ──
    log_level: str
    log_file: str

    # ── UI ──
    theme: str
    accent_color: str

    # ── Safety ──
    extra_allowed_commands: list[str] = field(default_factory=list)
    auto_approve: bool = False

    # ── Voice ──
    voice_enabled: bool = False
    tts_rate: int = 175

    # ── OS (injected at startup) ──
    os_info: OSInfo = field(default_factory=detect_os)

    # ── Baseline safe commands (always allowed without confirmation) ──
    SAFE_COMMANDS: tuple[str, ...] = (
        "ls", "ll", "la", "dir",
        "pwd", "whoami", "hostname",
        "cat", "head", "tail", "less", "more", "wc",
        "echo", "printf",
        "find", "locate", "which", "where", "type",
        "grep", "rg", "ag", "awk", "sed",  # read-only search
        "git status", "git log", "git diff", "git branch", "git remote",
        "git show", "git stash list",
        "python --version", "python3 --version",
        "node --version", "npm --version", "npx --version",
        "tree", "file", "stat", "df", "du",
        "date", "uptime", "uname",
        "env", "printenv",
    )

    # ── Destructive patterns (always denied) ──
    DENIED_PATTERNS: tuple[str, ...] = (
        "rm -rf /",
        "rm -rf ~",
        "rm -rf /*",
        "mkfs",
        "dd if=",
        ":(){",                # fork bomb
        "> /dev/sd",
        "chmod -R 777 /",
        "chown -R",
        "shutdown",
        "reboot",
        "init 0",
        "init 6",
        "halt",
        "poweroff",
        "format c:",
    )


def load_config() -> FridayConfig:
    """
    Build a FridayConfig from environment variables.

    Raises
    ------
    SystemExit
        If required API key is missing.
    """
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    if not gemini_key or gemini_key == "your_gemini_api_key_here":
        raise SystemExit(
            "GEMINI_API_KEY is not set. Copy .env.example to .env and fill in your key.\n"
            "  cp .env.example .env && nano .env"
        )

    extra_cmds_raw = os.getenv("FRIDAY_EXTRA_ALLOWED_COMMANDS", "")
    extra_cmds = [c.strip() for c in extra_cmds_raw.split(",") if c.strip()]

    return FridayConfig(
        gemini_api_key=gemini_key,
        groq_api_key=os.getenv("GROQ_API_KEY", ""),
        model=os.getenv("FRIDAY_MODEL", "gemini-2.5-flash"),
        groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        log_level=os.getenv("FRIDAY_LOG_LEVEL", "INFO"),
        log_file=os.getenv("FRIDAY_LOG_FILE", "friday.log"),
        theme=os.getenv("FRIDAY_THEME", "dark"),
        accent_color=os.getenv("FRIDAY_ACCENT_COLOR", "#7C3AED"),
        extra_allowed_commands=extra_cmds,
        auto_approve=os.getenv("FRIDAY_AUTO_APPROVE", "false").lower() == "true",
        voice_enabled=os.getenv("VOICE_ENABLED", "false").lower() == "true",
        tts_rate=int(os.getenv("TTS_RATE", "175")),
    )
