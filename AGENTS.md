# AGENTS.md — FRIDAY Architecture Guide

> This file describes FRIDAY's internal architecture for future
> agent-assisted development on FRIDAY itself.

## Overview

FRIDAY is a terminal-native AI developer agent built on the
**Google Antigravity Python SDK**. It takes natural-language commands
and autonomously executes OS-level actions (shell commands, file
management, app launching, error diagnosis) on Linux and macOS.

## Codebase Structure

```
friday/
├── main.py              # CLI entry point — asyncio loop, no logic
├── config.py             # .env loader, typed FridayConfig dataclass
├── agent/
│   ├── core.py           # Builds LocalAgentConfig + system instructions
│   ├── policies.py       # allow/deny/ask_user rules (SDK hooks.policy)
│   ├── hooks.py          # Pre/post tool call logging, error recovery
│   └── fallback.py       # Groq failover client
├── tools/
│   ├── shell.py          # THE central run_shell (only subprocess call)
│   ├── filesystem.py     # create/read/write/delete files & dirs
│   ├── apps.py           # open_url, open_app, open_in_ide (OS-aware)
│   └── diagnostics.py    # Error capture, file diagnosis, patching
├── ui/
│   ├── console.py        # Rich banner, prompts, streaming output
│   └── formatting.py     # Panels, syntax highlighting, diffs
└── utils/
    ├── os_detect.py      # Platform detection (single source of truth)
    └── logger.py         # Dual logger: Rich console + JSON-lines file
```

## Key Design Decisions

### 1. Single Shell Gateway
Every subprocess call goes through `tools/shell.py:run_shell()`.
No other module imports subprocess. This centralizes:
- Policy enforcement (deny-list checking)
- Logging (every command is audited)
- Error capture (stderr stored for diagnostics)

### 2. OS Detection at Startup
`utils/os_detect.py:detect_os()` runs once and returns a frozen
`OSInfo` dataclass. This is injected into:
- The agent's system instructions (so the LLM knows which commands to use)
- `tools/apps.py` (for xdg-open vs open dispatch)
- The startup banner

### 3. Policy-Gated Tools
Using the SDK's `deny/allow/ask_user` from
`google.antigravity.hooks.policy`:
- Read-only tools (read_file, list_directory) → `allow`
- Write/destructive tools → `ask_user` with console confirmation
- Known-destructive patterns (rm -rf /) → denied in run_shell itself

### 4. Config-Driven
All tunable values live in `.env` / `FridayConfig`:
- Model names, API keys
- Allowed/denied command patterns
- UI theme, log level
- Auto-approve mode for demos

### 5. Streaming Output
The agent uses `async for token in response` to stream reasoning
and output live to the terminal, not batched.

## Adding a New Tool

1. Create the function in the appropriate `tools/` module
2. Register it in `agent/core.py:collect_tools()`
3. Add a policy rule in `agent/policies.py:build_policies()`
4. Add tests in `tests/`

## Fallback Strategy

If Gemini returns a quota/rate-limit error, `main.py` catches it,
checks `fallback.is_quota_error()`, and routes the prompt through
`fallback.groq_chat()` with the same system instructions.
