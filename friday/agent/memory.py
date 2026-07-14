"""
memory.py — Lightweight SQLite-backed memory store for agent context.
Tracks preferences and recent interactions.
"""

import sqlite3
import datetime
import os
from pathlib import Path

DB_PATH = Path(os.path.expanduser("~/.friday/memory.db"))

def _init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                user_input TEXT,
                action_taken TEXT,
                success BOOLEAN
            )
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS preferences (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')

def log_interaction(user_input: str, action_taken: str, success: bool) -> None:
    """Log an interaction to the database."""
    if not user_input:
        return
    _init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('''
            INSERT INTO interactions (timestamp, user_input, action_taken, success)
            VALUES (?, ?, ?, ?)
        ''', (datetime.datetime.now().isoformat(), user_input, action_taken, bool(success)))

def set_preference(key: str, value: str) -> None:
    """Store a key-value preference."""
    _init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('''
            INSERT OR REPLACE INTO preferences (key, value)
            VALUES (?, ?)
        ''', (key, value))

def get_context_summary() -> str:
    """Returns a short paragraph summarizing user preferences and the last few interactions."""
    _init_db()
    with sqlite3.connect(DB_PATH) as conn:
        prefs = conn.execute("SELECT key, value FROM preferences").fetchall()
        recent = conn.execute("SELECT user_input, action_taken, success FROM interactions ORDER BY id DESC LIMIT 5").fetchall()
        
    summary = []
    if prefs:
        summary.append("User Preferences: " + ", ".join([f"{k}={v}" for k, v in prefs]))
        
    if recent:
        summary.append("Recent Interactions (latest first):")
        for inp, act, succ in recent:
            status = "Success" if succ else "Failed"
            summary.append(f"- User: \"{inp}\" -> Action: {act} ({status})")
            
    if not summary:
        return ""
    return "\n".join(summary)
