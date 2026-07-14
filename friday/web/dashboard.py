"""
friday/web/dashboard.py
Read-only FastAPI dashboard to display FRIDAY's internal state, SQLite memory interactions,
and logs via a simple, framework-less HTML interface polling every 1.5s.
"""

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import sqlite3
import os
from pathlib import Path

app = FastAPI()

DB_PATH = Path(os.path.expanduser("~/.friday/memory.db"))
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
LOG_PATH = PROJECT_ROOT / "friday.log"

HTML_CONTENT = """
<!DOCTYPE html>
<html>
<head>
    <title>FRIDAY Dashboard</title>
    <style>
        body {
            background-color: #0c0c0c;
            color: #d1d5db;
            font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
            margin: 0;
            padding: 2rem;
            display: flex;
            flex-direction: column;
            align-items: center;
        }
        #container {
            width: 100%;
            max-width: 900px;
        }
        .header {
            color: #7C3AED; /* FRIDAY purple */
            font-size: 2.2rem;
            margin-bottom: 2rem;
            border-bottom: 2px solid #6D28D9;
            padding-bottom: 0.5rem;
            font-weight: bold;
        }
        .status-box {
            background-color: #16161a;
            border: 1px solid #2d2d35;
            border-radius: 8px;
            padding: 1.5rem;
            margin-bottom: 1.5rem;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.3);
        }
        .status-label {
            color: #6b7280;
            font-size: 0.85rem;
            text-transform: uppercase;
            letter-spacing: 0.1em;
            margin-bottom: 0.8rem;
        }
        .status-value {
            font-size: 1.5rem;
            color: #22d3ee; /* cyan */
            font-weight: bold;
        }
        .user-text {
            color: #fbbf24; /* yellow */
            margin-bottom: 0.8rem;
            font-size: 1.1rem;
        }
        .agent-text {
            color: #4ade80; /* green */
            white-space: pre-wrap;
            line-height: 1.5;
            font-size: 1.1rem;
        }
        .tier-badge {
            display: inline-block;
            background-color: #7C3AED;
            color: #ffffff;
            font-size: 0.8rem;
            padding: 0.2rem 0.6rem;
            border-radius: 12px;
            margin-bottom: 0.5rem;
            font-weight: bold;
        }
        .logs {
            background-color: #000000;
            padding: 1rem;
            border-radius: 6px;
            font-size: 0.9rem;
            overflow-x: auto;
            color: #9ca3af;
            line-height: 1.4;
            border: 1px solid #1f2937;
        }
    </style>
</head>
<body>
    <div id="container">
        <div class="header">🤖 FRIDAY HUD</div>
        
        <div class="status-box">
            <div class="status-label">Engine Status</div>
            <div class="status-value" id="status-text">INITIALIZING...</div>
        </div>
        
        <div class="status-box">
            <div class="status-label">Last Interaction</div>
            <div id="latest-interaction">
                <div class="user-text">Waiting for input...</div>
            </div>
        </div>

        <div class="status-box">
            <div class="status-label">Live System Logs</div>
            <div class="logs" id="logs-container">
            </div>
        </div>
    </div>

    <script>
        async function updateDashboard() {
            try {
                const response = await fetch('/status');
                const data = await response.json();
                
                document.getElementById('status-text').innerText = data.status;
                
                if (data.last_interaction) {
                    let interactionHtml = `<div class="user-text">➜ "${data.last_interaction.user_input}"</div>`;
                    
                    if (data.tier) {
                        interactionHtml += `<div class="tier-badge">Powered by: ${data.tier}</div>`;
                    }
                    
                    let agentRes = data.last_interaction.action_taken;
                    interactionHtml += `<div class="agent-text">${agentRes}</div>`;
                    
                    document.getElementById('latest-interaction').innerHTML = interactionHtml;
                }
                
                if (data.logs) {
                    document.getElementById('logs-container').innerText = data.logs.join('\\n');
                }
            } catch (e) {
                console.error("Failed to fetch status:", e);
                document.getElementById('status-text').innerText = "DISCONNECTED 🔴";
            }
        }
        
        setInterval(updateDashboard, 1500);
        updateDashboard();
    </script>
</body>
</html>
"""

def get_last_lines(filepath: Path, n: int = 15) -> list[str]:
    if not filepath.exists():
        return ["No log file found at " + str(filepath)]
    try:
        import json
        with open(filepath, 'r') as f:
            lines = f.readlines()[-n:]
            formatted = []
            for l in lines:
                l = l.strip()
                try:
                    data = json.loads(l)
                    ts = data.get("ts", "").split("T")[1][:8] if "T" in data.get("ts", "") else ""
                    level = data.get("level", "INFO")
                    msg = data.get("message", "")
                    formatted.append(f"[{ts}] {level} - {msg}")
                except:
                    formatted.append(l)
            return formatted
    except Exception as e:
        return [f"Error reading logs: {e}"]

def guess_status(logs: list[str]) -> str:
    if not logs:
        return "IDLE 💤"
        
    # Read bottom-up to find the most recent state change
    for log in reversed(logs):
        lower_log = log.lower()
        if "listening" in lower_log or "audio" in lower_log or "speak now" in lower_log:
            return "LISTENING 🎙️"
        if "thinking" in lower_log or "agent path taken" in lower_log or "performing web search" in lower_log or "router path taken" in lower_log:
            return "THINKING 🤔"
        if "executed" in lower_log or "fallback" in lower_log or "saying:" in lower_log or "done." in lower_log or "completed" in lower_log or "entering text loop" in lower_log:
            return "SPEAKING / IDLE ✅"
            
    return "IDLE 💤"

def extract_tier(action_text: str) -> str:
    if "Gemini" in action_text: return "Gemini ☁️"
    if "Groq" in action_text: return "Groq ⚡"
    if "Local Model" in action_text or "Ollama" in action_text: return "Ollama 🦙"
    return "Router (Fast Path) ⚡"

@app.get("/")
def get_dashboard():
    return HTMLResponse(content=HTML_CONTENT)

@app.get("/status")
def get_status():
    last_interaction = None
    if DB_PATH.exists():
        try:
            with sqlite3.connect(DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute("SELECT user_input, action_taken, success FROM interactions ORDER BY id DESC LIMIT 1").fetchone()
                if row:
                    last_interaction = dict(row)
        except Exception as e:
            print("DB read error:", e)
            
    logs = get_last_lines(LOG_PATH, 15)
    status = guess_status(logs)
    
    tier = None
    if last_interaction:
        tier = extract_tier(last_interaction.get("action_taken", ""))
        
    return {
        "status": status,
        "last_interaction": last_interaction,
        "tier": tier,
        "logs": logs
    }
