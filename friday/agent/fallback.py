import json
import logging
import re
import urllib.parse
from typing import Any, Tuple

import requests

logger = logging.getLogger("friday")

_groq_client: Any = None
_groq_model: str = ""

# Track API cooldowns due to 429 Rate Limits
_cooldowns: dict[str, float] = {}

def extract_cooldown(err_str: str) -> float:
    import re
    # Try to find "retry in X.XXs" or "try again in XhYmZ.Zs"
    match = re.search(r'(?:retry|try again) in (?:(\d+)h)?(?:(\d+)m)?([\d\.]+)s', err_str, re.IGNORECASE)
    if match:
        h = float(match.group(1) or 0)
        m = float(match.group(2) or 0)
        s = float(match.group(3) or 0)
        return h * 3600 + m * 60 + s
    return 60.0  # default 60s cooldown if parsing fails


def init_groq_fallback(api_key: str, model: str) -> bool:
    """Initialize the Groq client. Returns True if successful."""
    global _groq_client, _groq_model
    if not api_key or api_key == "your_groq_api_key_here":
        logger.info("Groq fallback not configured (no API key)")
        return False
    try:
        from groq import Groq
        _groq_client = Groq(api_key=api_key)
        _groq_model = model
        logger.info(f"Groq fallback initialized with model: {model}")
        return True
    except ImportError:
        logger.warning("groq package not installed, fallback disabled")
        return False
    except Exception as e:
        logger.warning(f"Failed to init Groq fallback: {e}")
        return False


async def try_gemini(agent_config, prompt: str, config, speaker=None, fallback_query: str = None, is_synthesis: bool = False) -> Tuple[str, str]:
    """Tier 1: Try Gemini using the Antigravity Agent. Fallback to Groq on failure."""
    logger.info("Tier 1: Trying Gemini...")
    fallback_q = fallback_query or prompt
    
    import time
    if "Gemini" in _cooldowns:
        if time.time() < _cooldowns["Gemini"]:
            logger.info("Tier 1 (Gemini) is on rate-limit cooldown. Skipping directly to Groq.")
            return try_groq(prompt, config, speaker, fallback_q, is_synthesis)
        else:
            del _cooldowns["Gemini"]
            
    try:
        from google.antigravity import Agent
        async with Agent(agent_config) as agent:
            response = await agent.chat(prompt)
            full_response = ""
            async for token in response:
                from friday.ui.console import print_streaming_token
                print_streaming_token(token)
                full_response += token
            
            if full_response.strip():
                logger.info("Tier 1 (Gemini) successfully answered.")
                return full_response, "Gemini"
            raise ValueError("Empty response from Gemini")
    except Exception as e:
        if is_quota_error(e):
            delay = extract_cooldown(str(e))
            _cooldowns["Gemini"] = time.time() + delay
            logger.warning(f"Tier 1 (Gemini) hit quota. Cooldown set for {delay:.0f}s.")
        else:
            logger.warning(f"Tier 1 (Gemini) failed: {e}")
        return try_groq(prompt, config, speaker, fallback_q, is_synthesis)


def try_groq(prompt: str, config, speaker=None, fallback_query: str = None, is_synthesis: bool = False) -> Tuple[str, str]:
    """Tier 2: Try Groq LLM fallback. Fallback to local model on failure."""
    logger.info("Tier 2: Trying Groq...")
    fallback_q = fallback_query or prompt
    
    import time
    if "Groq" in _cooldowns:
        if time.time() < _cooldowns["Groq"]:
            logger.info("Tier 2 (Groq) is on rate-limit cooldown. Skipping directly to Local Model.")
            return try_local_model(prompt, config, speaker, fallback_q, is_synthesis)
        else:
            del _cooldowns["Groq"]
            
    if _groq_client is None:
        logger.warning("Tier 2 (Groq) is not initialized.")
        return try_local_model(prompt, config, speaker, fallback_q, is_synthesis)
        
    try:
        from friday.agent.core import build_system_instructions
        system = build_system_instructions(config)
        res = groq_chat(prompt, system)
        if res:
            logger.info("Tier 2 (Groq) successfully answered.")
            return res, "Groq"
        raise ValueError("Empty response from Groq")
    except Exception as e:
        if is_quota_error(e) or "rate limit reached" in str(e).lower():
            delay = extract_cooldown(str(e))
            _cooldowns["Groq"] = time.time() + delay
            logger.warning(f"Tier 2 (Groq) hit quota. Cooldown set for {delay:.0f}s.")
        else:
            logger.warning(f"Tier 2 (Groq) failed: {e}")
        return try_local_model(prompt, config, speaker, fallback_q, is_synthesis)


def try_local_model(prompt: str, config, speaker=None, fallback_query: str = None, is_synthesis: bool = False) -> Tuple[str, str]:
    """Tier 3: Try Local Ollama server. Fallback to Google Search on failure."""
    logger.info("Tier 3: Trying Local Model (Ollama)...")
    fallback_q = fallback_query or prompt
    
    import subprocess
    import time
    import os
    
    # Quick health check
    server_running = False
    try:
        resp = requests.get("http://localhost:11434/api/tags", timeout=1.5)
        resp.raise_for_status()
        server_running = True
    except requests.exceptions.RequestException:
        pass
        
    if not server_running:
        logger.info("Ollama server not responding. Attempting to start 'ollama serve'...")
        try:
            devnull = open(os.devnull, 'w')
            subprocess.Popen(["ollama", "serve"], stdout=devnull, stderr=devnull)
            time.sleep(2.5)  # Wait for server to bind port
            
            # Re-check health
            resp = requests.get("http://localhost:11434/api/tags", timeout=1.5)
            resp.raise_for_status()
            server_running = True
            logger.info("Successfully started Ollama server.")
        except Exception as e:
            logger.warning(f"Ollama not installed/running — skipping Tier 3. ({e})")
            
    if not server_running:
        return deterministic_search_fallback(fallback_q, speaker, is_synthesis)

    try:
        from friday.agent.core import build_system_instructions
        system = build_system_instructions(config)
        res = local_model_chat(prompt, system, speaker)
        if res:
            logger.info("Tier 3 (Local Model - Ollama) successfully answered.")
            return res, "Local Model"
        raise ValueError("Empty response from local model")
    except Exception as e:
        logger.warning(f"Tier 3 (Local Model) failed: {e}")
        return deterministic_search_fallback(fallback_q, speaker, is_synthesis)


def deterministic_search_fallback(prompt: str, speaker=None, is_synthesis: bool = False) -> Tuple[str, str]:
    """Tier 4: Opens Google Search directly for query. Bypasses LLM entirely."""
    logger.info("Tier 4: Triggering Deterministic Search Fallback...")
    
    # Strip question marks
    query = re.sub(r'\?+$', '', prompt.strip())
    # Match and strip common leading question/search verbs/helpers
    pattern = r'^(?:what\s+is|what\s+are|who\s+is|where\s+is|how\s+to|how\s+do\s+i|how\s+does|can\s+you|tell\s+me\s+about|search\s+for|search|lookup|google)\s+'
    query = re.sub(pattern, '', query, flags=re.IGNORECASE).strip()
    
    if not query:
        query = prompt.strip()
        
    try:
        from friday.tools.apps import open_url_search
        result = open_url_search("google", query)
        
        if is_synthesis:
            msg = "All AI models are currently unavailable, so I've opened the search results in your browser instead of summarizing them."
        else:
            msg = f"No LLM models were available. Opened Google search for: '{query}'"
            
        logger.info(f"Tier 4 (Deterministic Search) successfully completed. Result: {result}")
        return msg, "Deterministic Search"
    except Exception as e:
        logger.error(f"Tier 4 (Deterministic Search) failed: {e}")
        return f"Failed to perform search: {e}", "Deterministic Search"


class ToolUseFailed(Exception):
    """Exception raised when a tool call has invalid syntax or cannot be parsed."""
    pass


_openai_tools = None
_tool_map = None


def generate_openai_tools() -> list[dict]:
    """Generate OpenAI-compatible tool schemas for all tools in ALL_TOOLS."""
    from friday.agent.core import ALL_TOOLS
    import inspect
    import re
    
    schemas = []
    for func in ALL_TOOLS:
        name = func.__name__
        doc = func.__doc__ or ""
        description = doc.split("\n\n")[0].strip() if doc else ""
        
        sig = inspect.signature(func)
        properties = {}
        required = []
        
        for param_name, param in sig.parameters.items():
            if param_name in ("self", "cls"):
                continue
                
            param_type = "string"
            if param.annotation == int:
                param_type = "integer"
            elif param.annotation == float:
                param_type = "number"
            elif param.annotation == bool:
                param_type = "boolean"
            elif param.annotation == list:
                param_type = "array"
                
            param_desc = ""
            if doc:
                match = re.search(rf"{param_name}\s*:\s*\w+.*?((?:\n\s+.*)+)", doc)
                if match:
                    param_desc = " ".join([line.strip() for line in match.group(1).strip().split("\n")]).strip()
                    
            properties[param_name] = {
                "type": param_type,
                "description": param_desc or f"The {param_name} parameter."
            }
            
            if param.default == inspect.Parameter.empty:
                required.append(param_name)
                
        schemas.append({
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required
                }
            }
        })
    return schemas


def get_openai_tools():
    global _openai_tools
    if _openai_tools is None:
        _openai_tools = generate_openai_tools()
    return _openai_tools


def get_tool_map():
    global _tool_map
    if _tool_map is None:
        from friday.agent.core import ALL_TOOLS
        _tool_map = {func.__name__: func for func in ALL_TOOLS}
    return _tool_map


def groq_chat(prompt: str, system: str = "") -> str | None:
    """Send a prompt to Groq and return the response text (with tool support)."""
    if _groq_client is None:
        return None
        
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    
    tools = get_openai_tools()
    tool_map = get_tool_map()
    
    def parse_and_execute_tool_calls(tool_calls) -> list[dict]:
        executed = []
        for tool_call in tool_calls:
            func_name = tool_call.function.name
            if func_name in tool_map:
                tool_func = tool_map[func_name]
                try:
                    args_str = tool_call.function.arguments
                    # Clean up JSON if LLM returned weird markdown wrappers
                    if isinstance(args_str, str):
                        args_str = re.sub(r"^```json\s*|\s*```$", "", args_str.strip(), flags=re.IGNORECASE)
                        function_args = json.loads(args_str)
                    else:
                        function_args = args_str
                except Exception as je:
                    raise ToolUseFailed(f"Invalid JSON arguments for {func_name}: {je}") from je
                
                logger.info(f"Groq fallback executing tool {func_name} with args {function_args}")
                function_response = tool_func(**function_args)
                executed.append(
                    {
                        "tool_call_id": tool_call.id,
                        "role": "tool",
                        "name": func_name,
                        "content": str(function_response),
                    }
                )
        return executed

    try:
        response = _groq_client.chat.completions.create(
            model=_groq_model,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            max_tokens=4096,
        )
        
        response_message = response.choices[0].message
        tool_calls = response_message.tool_calls

        if tool_calls:
            messages.append(response_message)
            try:
                # First attempt to parse and execute
                tool_responses = parse_and_execute_tool_calls(tool_calls)
            except ToolUseFailed as e:
                # Retry once
                logger.warning(f"Groq tool parsing failed: {e}. Retrying once with system correction...")
                messages.append({
                    "role": "system",
                    "content": "Your last function call had invalid JSON arguments. Respond with a valid tool call using proper JSON syntax."
                })
                retry_response = _groq_client.chat.completions.create(
                    model=_groq_model,
                    messages=messages,
                    tools=tools,
                    tool_choice="auto",
                    max_tokens=4096,
                )
                retry_message = retry_response.choices[0].message
                retry_tool_calls = retry_message.tool_calls
                if not retry_tool_calls:
                    return retry_message.content
                
                messages.append(retry_message)
                tool_responses = parse_and_execute_tool_calls(retry_tool_calls)
                
            messages.extend(tool_responses)
            
            second_response = _groq_client.chat.completions.create(
                model=_groq_model,
                messages=messages,
                max_tokens=4096,
            )
            return second_response.choices[0].message.content

        return response_message.content
    except Exception as e:
        logger.error(f"Groq fallback error: {e}")
        raise e


def local_model_chat(prompt: str, system: str = "", speaker=None) -> str:
    import json
    import re
    import sys
    import requests
    
    url = "http://localhost:11434/v1/chat/completions"
    headers = {"Content-Type": "application/json"}
    
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    
    tools = get_openai_tools()
    tool_map = get_tool_map()
    
    def stream_request(payload: dict) -> dict:
        """Sends a streaming request and yields content incrementally or buffers tool calls."""
        payload["stream"] = True
        response = requests.post(url, json=payload, headers=headers, stream=True, timeout=300)
        response.raise_for_status()
        
        full_content = ""
        current_sentence = ""
        tool_calls_buffer = {}
        is_tool_call = False
        
        for line in response.iter_lines():
            if line:
                line = line.decode('utf-8')
                if line.startswith("data: "):
                    data_str = line[6:]
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        
                        if "tool_calls" in delta:
                            is_tool_call = True
                            for tc in delta["tool_calls"]:
                                index = tc.get("index", 0)
                                if index not in tool_calls_buffer:
                                    tool_calls_buffer[index] = {"id": tc.get("id", ""), "type": "function", "function": {"name": "", "arguments": ""}}
                                
                                if "id" in tc and tc["id"]:
                                    tool_calls_buffer[index]["id"] = tc["id"]
                                if "function" in tc:
                                    if "name" in tc["function"] and tc["function"]["name"]:
                                        tool_calls_buffer[index]["function"]["name"] += tc["function"]["name"]
                                    if "arguments" in tc["function"] and tc["function"]["arguments"]:
                                        tool_calls_buffer[index]["function"]["arguments"] += tc["function"]["arguments"]
                        
                        if not is_tool_call and "content" in delta and delta["content"]:
                            token = delta["content"]
                            full_content += token
                            current_sentence += token
                            sys.stdout.write(token)
                            sys.stdout.flush()
                            
                            if speaker and any(punct in token for punct in ['.', '!', '?']):
                                # Extract sentence by punctuation
                                for i, char in enumerate(current_sentence):
                                    if char in ['.', '!', '?']:
                                        sentence_to_speak = current_sentence[:i+1]
                                        if sentence_to_speak.strip():
                                            speaker.say(sentence_to_speak.strip())
                                        current_sentence = current_sentence[i+1:]
                                        break
                    except json.JSONDecodeError:
                        pass
                        
        if not is_tool_call:
            if speaker and current_sentence.strip():
                speaker.say(current_sentence.strip())
            print()
            return {"content": full_content}
        else:
            tcs = [tool_calls_buffer[i] for i in sorted(tool_calls_buffer.keys())]
            return {"tool_calls": tcs, "content": full_content}
    
    payload = {
        "model": "llama3.2:3b",
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",
    }
    
    try:
        message = stream_request(payload)
        
        def process_tool_calls(msg) -> list:
            t_calls = msg.get("tool_calls", [])
            content = msg.get("content", "") or ""
            
            if not t_calls and (content.strip().startswith('{"name":') or content.strip().startswith('```json')):
                raise ToolUseFailed("Model returned raw JSON in content block instead of a proper tool call format.")
                
            executed = []
            for tool_call in t_calls:
                func_name = tool_call.get("function", {}).get("name")
                if func_name in tool_map:
                    tool_func = tool_map[func_name]
                    args = tool_call.get("function", {}).get("arguments", "{}")
                    try:
                        if isinstance(args, str):
                            args = re.sub(r"^```json\s*|\s*```$", "", args.strip(), flags=re.IGNORECASE)
                            function_args = json.loads(args)
                        else:
                            function_args = args
                    except Exception as je:
                        raise ToolUseFailed(f"Invalid JSON arguments for {func_name}: {je}") from je
                        
                    logger.info(f"Local model executing tool {func_name} with args {function_args}")
                    function_response = tool_func(**function_args)
                    
                    executed.append(
                        {
                            "tool_call_id": tool_call.get("id"),
                            "role": "tool",
                            "name": func_name,
                            "content": str(function_response),
                        }
                    )
            return executed

        try:
            tool_responses = process_tool_calls(message)
            tool_calls_existed = bool(message.get("tool_calls", []))
        except ToolUseFailed as e:
            logger.warning(f"Local model tool parsing failed: {e}. Retrying once...")
            messages.append(message)
            messages.append({
                "role": "user",
                "content": "Your previous response contained invalid JSON for a tool call. Respond with a valid, properly-formatted function call."
            })
            retry_payload = {
                "model": "llama3.2:3b",
                "messages": messages,
                "tools": tools,
                "tool_choice": "auto",
            }
            message = stream_request(retry_payload)
            tool_responses = process_tool_calls(message)
            tool_calls_existed = bool(message.get("tool_calls", []))
            
        if tool_calls_existed or tool_responses:
            messages.append(message)
            messages.extend(tool_responses)
            
            second_payload = {
                "model": "llama3.2:3b",
                "messages": messages,
            }
            
            second_message = stream_request(second_payload)
            return second_message.get("content", "")
            
        return message.get("content", "")
    except Exception as e:
        logger.error(f"Local model fallback error: {e}")
        raise e


def warmup_ollama() -> None:
    """Send a tiny request to load the model into memory."""
    try:
        payload = {
            "model": "llama3.2:3b",
            "messages": [{"role": "user", "content": "hi"}],
            "max_tokens": 1
        }
        # Fire and forget with short timeout
        requests.post(
            "http://localhost:11434/v1/chat/completions",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=2
        )
    except Exception:
        pass


def is_quota_error(error: Exception) -> bool:
    """Check if an error indicates Gemini quota exhaustion."""
    err_str = str(error).lower()
    return any(kw in err_str for kw in ("quota", "rate limit", "429", "resource exhausted"))


