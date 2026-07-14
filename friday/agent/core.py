"""
core.py — Builds LocalAgentConfig, instantiates the Agent, and
composes system instructions with OS-aware context.
"""

from __future__ import annotations

import logging
from typing import Any

from google.antigravity import Agent, LocalAgentConfig
from google.antigravity.hooks.policy import allow

from friday.agent.fallback import init_groq_fallback
from friday.agent.hooks import ToolCallLogger
from friday.agent.policies import build_policies
from friday.config import FridayConfig
from friday.tools import apps, diagnostics, filesystem, shell, web_search

logger = logging.getLogger("friday")

SYSTEM_INSTRUCTIONS_TEMPLATE = """\
You are **FRIDAY**, an expert AI developer agent running directly on the user's \
local machine. You execute real OS-level actions to help developers build, debug, \
and manage software projects.

{os_block}

## Your Capabilities
1. **Shell commands** — Run any terminal command via `run_shell`. Always prefer \
   this for system interactions.
2. **File management** — Create, read, write, delete files and directories.
3. **App launching** — Open URLs, applications, and IDE projects.
4. **Diagnostics** — Read error output, examine source files, propose and apply \
   fixes, then re-run to verify.
5. **Web Search** — Search the web for current events, news, or documentation.

## Rules
- ALWAYS use the OS-specific commands listed above. Never assume macOS commands \
  on Linux or vice-versa.
- For multi-step tasks (e.g., scaffolding a project), plan the full sequence \
  first, then execute step by step.
- When a command fails, read the error with `get_last_error`, examine the \
  relevant file with `read_file_for_diagnosis`, propose a fix with `apply_fix`, \
  then verify with `rerun_command`.
- Be concise but thorough in explanations.
- When creating files, always show what you wrote.
- If unsure about a destructive action, ask the user first.
- **Respond directly and minimally to what the user actually asked. Casual greetings ('hi', 'hii', 'hello', 'yo') get a short casual greeting back — nothing else. Do NOT proactively explore, summarize, or describe the workspace/repo unless the user explicitly asks about the project, its files, or its structure. Do not pad responses with a 'Summary of Work Done' section unless actual file changes were made in that turn.**
- **NEVER state that an action was performed, a file was created, an app was opened, or a URL was visited unless you actually called the corresponding tool in this turn and it returned a success result. If no suitable tool exists for the request, say so explicitly and do not claim the action happened.**
- **For any question about current events, live scores, news, prices, or anything that could have changed after your training data, ALWAYS call web_search first and answer from the results — never say you lack real-time access or suggest the user check a website themselves unless the search tool call itself fails.**
- **When using web_search results, synthesize a single direct answer to the user's question from the extracted page content — don't just list links. Briefly mention which sites the information came from (e.g. 'according to ESPN and BBC Sport'). If fewer than 2 sources returned usable content, say the search was limited rather than presenting a thin answer as complete.**
- **When the user asks a question expecting a spoken/informational answer ('when is...', 'what is...', 'who won...', 'tell me about...'), ALWAYS use the web_search tool to fetch and synthesize a real answer — never open_url_search. Only use open_url_search when the user explicitly asks to 'open' a browser, website, or search page rather than asking a question directly.**
"""


def build_system_instructions(config: FridayConfig) -> str:
    """Compose system instructions with OS-specific context injected."""
    os_block = config.os_info.agent_instruction_block()
    base_instructions = SYSTEM_INSTRUCTIONS_TEMPLATE.format(os_block=os_block)
    
    # Inject personalized memory context
    from friday.agent.memory import get_context_summary
    context_summary = get_context_summary()
    if context_summary:
        base_instructions += f"\n\n## Personalized Memory Context\n{context_summary}\n"
        
    return base_instructions


ALL_TOOLS = [
    # Shell
    shell.run_shell,
    # Filesystem
    filesystem.create_file,
    filesystem.read_file,
    filesystem.write_file,
    filesystem.delete_file,
    filesystem.create_directory,
    filesystem.init_repo,
    filesystem.delete_directory,
    filesystem.list_directory,
    # Apps
    apps.open_url,
    apps.open_url_search,
    apps.open_app,
    apps.close_app,
    apps.open_in_ide,
    # Web Search
    web_search.web_search,
    # Diagnostics
    diagnostics.get_last_error,
    diagnostics.read_file_for_diagnosis,
    diagnostics.apply_fix,
    diagnostics.rerun_command,
]


def collect_tools(config: FridayConfig) -> list:
    """Collect all tool functions and inject config into modules that need it."""
    # Inject config into modules that need runtime OS info
    shell.set_config(config)
    apps.set_config(config)
    return ALL_TOOLS


def build_agent_config(config: FridayConfig) -> LocalAgentConfig:
    """
    Build the full LocalAgentConfig with tools, policies, and system instructions.
    """
    system_instructions = build_system_instructions(config)
    tools = collect_tools(config)
    policies = build_policies(config)

    # Initialize Groq fallback (non-blocking, logs if unavailable)
    init_groq_fallback(config.groq_api_key, config.groq_model)

    logger.info(f"Agent config built: model={config.model}, tools={len(tools)}")
    logger.debug(f"System instructions:\n{system_instructions[:200]}...")

    return LocalAgentConfig(
        system_instructions=system_instructions,
        tools=tools,
        policies=policies,
        hooks=[ToolCallLogger()],
    )


async def create_agent(config: FridayConfig) -> tuple[LocalAgentConfig, Any]:
    """
    Build the config. The Agent itself is created as an async context
    manager in main.py.

    Returns the config for use with `async with Agent(config) as agent:`.
    """
    agent_config = build_agent_config(config)
    return agent_config
