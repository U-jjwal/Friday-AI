"""
main.py — FRIDAY entry point. CLI loop only — no business logic here.

Supports two interaction modes:
  - Text mode (default): type commands, read responses
  - Voice mode (--voice): speak commands, hear responses, fallback to typing

Usage:
  friday              # Text mode (default)
  friday --voice      # Opt-in voice mode
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import logging

from friday.config import load_config
from friday.utils.logger import setup_logger
from friday.ui.console import (
    print_banner,
    print_welcome,
    get_user_input,
    print_agent_response,
    print_error,
    print_streaming_token,
    print_separator,
    print_thinking,
)


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        prog="friday",
        description="FRIDAY — Terminal-native AI Developer Agent",
    )
    parser.add_argument(
        "--voice", action="store_true",
        help="Enable opt-in voice mode (speak commands, hear short summaries)",
    )
    return parser.parse_args()



async def handle_agent_turn(agent_config, user_input: str, config, speaker=None) -> None:
    """Execute the agent turn with streaming output and optional TTS."""
    from friday.agent.router import IntentRouter
    
    logger = logging.getLogger("friday")
    console_mod = __import__("friday.utils.logger", fromlist=["get_console"])
    console = console_mod.get_console()

    # 1. Try Router first
    router = IntentRouter()
    action = router.match(user_input)

    if action:
        console.print("[dim italic blue]⚡ Fast path: Intent matched (bypassing LLM)[/]")
        logger.info(f"Router path taken for intent: {action.tool_name}")
        print_thinking()
        
        try:
            if action.tool_name == "synthesize_search":
                # Execute web_search tool (Stage 1 & 2: Search + Extract)
                extracted_content = action.tool_func(**action.kwargs)
                
                # Pass extracted content to LLM fallback chain for synthesis
                query = action.kwargs["query"]
                synthesis_prompt = (
                    f"Synthesize a direct answer to the query from this extracted content, citing 2-3 sources by name. "
                    f"Only state a specific date, score, or fact if it is explicitly present in the extracted source text. "
                    f"If fewer than 2 sources contain the specific fact requested, or if sources appear to conflict, "
                    f"say so explicitly rather than picking one confidently.\n\n"
                    f"Query: {query}\n\nSearch Results:\n{extracted_content}"
                )
                
                from friday.agent.fallback import try_gemini
                response_text, tier = await try_gemini(
                    agent_config, 
                    synthesis_prompt, 
                    config, 
                    speaker,
                    fallback_query=query,
                    is_synthesis=True
                )
                
                if response_text.strip():
                    from friday.ui.console import build_response
                    safe_res = build_response(response_text, tier, user_input=user_input)
                    print_agent_response(safe_res)
                    if speaker and tier != "Local Model":
                        speaker.say(response_text) # Speak raw text, not formatting
            else:
                # Execute the deterministic tool directly
                result = action.tool_func(**action.kwargs)
                
                from friday.ui.console import build_response
                safe_res = build_response(str(result), action.tool_name, user_input=user_input)
                
                # Print and speak confirmation
                print_agent_response(safe_res)
                if speaker:
                    speaker.say(str(result))
        except Exception as e:
            msg = f"Failed to execute {action.tool_name}: {e}"
            print_error(msg)
            if speaker:
                speaker.say(msg)
            from friday.agent.memory import log_interaction
            log_interaction(user_input, f"Failed to execute {action.tool_name}: {e}", False)
        return

    # 2. Fall back to LLM Agent path
    console.print("[dim italic blue]🤖 Agent path: Sending to LLM...[/]")
    logger.info("Agent path taken (no router match)")
    print_thinking()

    try:
        from friday.agent.fallback import try_gemini
        response_text, tier = await try_gemini(agent_config, user_input, config, speaker)

        if response_text.strip():
            from friday.ui.console import build_response
            safe_res = build_response(response_text, tier, user_input=user_input)
            print_agent_response(safe_res)
                
            if speaker and tier != "Local Model":
                speaker.say(response_text) # Speak raw text without visual markdown

    except Exception as e:
        logger.error(f"Agent error in fallback chain: {e}", exc_info=True)
        print_error(f"Agent error: {e}")
        if speaker:
            speaker.say(f"I encountered an error: {e}")
        from friday.agent.memory import log_interaction
        log_interaction(user_input, f"Fallback chain error: {e}", False)


async def run_voice_loop(agent_config, config) -> None:
    """Interactive voice loop — continuous listening with 'friday' wake word."""
    import os
    
    # Suppress JACK and BlueALSA probing noise BEFORE importing audio libs
    os.environ["JACK_NO_START_SERVER"] = "1"
    os.environ["ALSA_CARD"] = "default"

    from friday.ui.voice import SpeechListener, Speaker
    import re
    
    console_mod = __import__("friday.utils.logger", fromlist=["get_console"])
    console = console_mod.get_console()

    listener = SpeechListener()
    speaker = Speaker(rate=config.tts_rate)

    # Greet the user with voice
    speaker.say("FRIDAY online and listening. Say 'FRIDAY' followed by your command.")

    while True:
        # Listen continuously without timing out to text
        user_input = listener.listen(timeout=None, phrase_time_limit=30.0)

        if not user_input:
            continue

        normalized = user_input.lower().strip()
        
        # Check for exit commands (can be said standalone)
        if normalized in (
            "exit", "quit", "bye", "goodbye", "stop",
            "shut down", "shutdown", "that's all",
        ):
            print_separator()
            speaker.say("Goodbye! FRIDAY signing off.")
            console.print("[dim]👋 Goodbye! FRIDAY signing off.[/dim]")
            break

        # Check for wake word
        if not normalized.startswith("friday"):
            console.print(f"[dim]Ignored (no wake word): {user_input}[/dim]")
            continue

        # Strip the wake word from the command
        command = re.sub(r'(?i)^friday\s*', '', user_input).strip()
        
        if not command:
            # They just said "Friday"
            speaker.say("Yes?")
            continue

        await handle_agent_turn(agent_config, command, config, speaker=speaker)
        print_separator()


async def run_text_loop(agent_config, config) -> None:
    """Interactive text loop — type commands, read responses."""
    while True:
        user_input = get_user_input()

        if not user_input:
            continue

        if user_input.lower() in ("exit", "quit", "q", "bye"):
            print_separator()
            from friday.utils.logger import get_console
            get_console().print("[dim]👋 Goodbye! FRIDAY signing off.[/dim]")
            break

        await handle_agent_turn(agent_config, user_input, config, speaker=None)
        print_separator()


async def main() -> None:
    """Async main — load config, build agent, run interaction loop."""
    args = parse_args()
    
    # ── Phase 1: Config & OS detection ──
    try:
        config = load_config()
    except SystemExit as e:
        print(f"\n{e}\n", file=sys.stderr)
        sys.exit(1)

    voice_mode = args.voice or config.voice_enabled

    logger = setup_logger(level=config.log_level, log_file=config.log_file)
    mode_label = "VOICE" if voice_mode else "TEXT"
    logger.info(f"FRIDAY starting ({mode_label} mode) — {config.os_info.summary()}")

    # ── Display startup UI ──
    print_banner(config.os_info)
    print_welcome()

    # ── Phase 2: Build agent ──
    try:
        from friday.agent.core import build_agent_config
        agent_config = build_agent_config(config)
    except ImportError as e:
        print_error(
            f"google-antigravity SDK not installed: {e}\n"
            "  Run: pip install google-antigravity"
        )
        sys.exit(1)
    except Exception as e:
        print_error(f"Failed to build agent config: {e}")
        sys.exit(1)

    # ── Phase 3: Run interaction loop ──
    try:
        # Pre-warm local model in background so it's ready for first request
        import threading
        from friday.agent.fallback import warmup_ollama
        threading.Thread(target=warmup_ollama, daemon=True).start()

        logger.info(f"Agent ready — entering {mode_label} loop")
        if voice_mode:
            await run_voice_loop(agent_config, config)
        else:
            await run_text_loop(agent_config, config)
    except Exception as e:
        logger.error(f"Fatal agent error: {e}", exc_info=True)
        print_error(f"Failed to start agent: {e}")
        sys.exit(1)


def cli_entry() -> None:
    """Synchronous entry point for the `friday` CLI command."""
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Interrupted. Goodbye!")
        sys.exit(0)


if __name__ == "__main__":
    cli_entry()
