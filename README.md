# 🤖 FRIDAY AI

> **The Ultimate Terminal-Native, OS-Level AI Developer Agent**

FRIDAY is a powerful, autonomous AI developer agent powered by the Google Antigravity SDK. It acts as your pair programmer right in your terminal, taking natural-language commands and seamlessly executing real OS-level actions. Whether you need to manage files, scaffold projects, launch applications, or diagnose and fix broken code, FRIDAY has you covered on both **Linux** and **macOS**.

---

## ✨ Key Features

- 🧠 **Natural Language to OS Actions**: Simply describe your intent, and FRIDAY executes the necessary commands.
- 🐧🍎 **Cross-Platform Compatibility**: Automatically detects your operating system (Linux or macOS) and utilizes the appropriate native commands.
- 🛡️ **Policy-Gated Safety**: Protects your system by requiring explicit approval for any potentially destructive commands.
- ⚡ **Real-Time Streaming Output**: Experience instant feedback with live streaming of the agent's reasoning and results, rather than waiting for batched responses.
- 🛠️ **Intelligent Error Auto-Fixer**: When things break, FRIDAY reads the errors, analyzes the source code, patches the issue, and re-runs the process.
- 📝 **Structured Auditing**: Features comprehensive JSON-lines audit trails alongside beautiful Rich-formatted console outputs.
- 🔄 **Automatic API Failover**: Integrated Groq fallback ensures uninterrupted service if Gemini quotas are exceeded.
- ⚙️ **Fully Configurable**: Highly customizable via a simple `.env` file—no hardcoded values.

---

## 🚀 Getting Started

Follow these instructions to set up FRIDAY on your local machine.

### 1. Prerequisites

- Python 3.10+
- Git

### 2. Installation

```bash
# Clone the repository
git clone https://github.com/U-jjwal/Friday-AI.git
cd Friday-AI

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate

# Install FRIDAY and development dependencies
pip install -e ".[dev]"
```

### 3. Configuration

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env to include your GEMINI_API_KEY and other preferences
nano .env
```

### 4. Usage

You can run FRIDAY either via the installed CLI or directly as a Python module:

```bash
# Using the CLI command
friday

# Or as a Python module
python -m friday.main
```

**Example Commands:**

```
friday ➜ What files are in this directory?
friday ➜ Scaffold a React app with Tailwind CSS
friday ➜ Open this project in VS Code
friday ➜ Fix the error in server.js
```

---

## 🏗️ Architecture

FRIDAY is built with a modular architecture for easy extension and maintainability:

```text
friday/
├── main.py              # Application entry point and async loop
├── config.py            # Environment loader and configuration management
├── agent/
│   ├── core.py          # Agent initialization and system prompt instructions
│   ├── policies.py      # Security rules (allow/deny/ask_user)
│   ├── hooks.py         # Pre/post tool execution hooks and logging
│   └── fallback.py      # Failover mechanisms (e.g., Groq fallback)
├── tools/
│   ├── shell.py         # Secure shell command executor
│   ├── filesystem.py    # File and directory management
│   ├── apps.py          # OS-aware application and IDE launcher
│   └── diagnostics.py   # Code diagnostics and automated patching
├── ui/
│   ├── console.py       # Rich terminal user interface
│   └── formatting.py    # Output formatting utilities
└── utils/
    ├── os_detect.py     # Cross-platform environment detection
    └── logger.py        # Dual logging system (Console + File)
```

---

## 🔒 Security Model

FRIDAY implements a robust multi-layered security model to prevent unintended destructive actions:

| Layer | Mechanism | Description |
|-------|-----------|-------------|
| **Deny** | `run_shell` | Blocks strictly destructive patterns (e.g., `rm -rf /`, `mkfs`, `dd`). |
| **Ask** | `ask_user` | Prompts for user confirmation before executing write or modify operations. |
| **Allow** | `allow` | Permits read-only operations (e.g., `read_file`, `list_directory`) without interruption. |

> **Note:** For demonstration purposes, you can enable auto-approval by setting `FRIDAY_AUTO_APPROVE=true` in your `.env` file. This is **not recommended** for production environments.

---

## ⚙️ Configuration Reference

All application settings are managed through the `.env` file. Refer to [`.env.example`](.env.example) for a complete list of configurable variables.

| Variable | Default Value | Description |
|----------|---------------|-------------|
| `GEMINI_API_KEY` | *required* | Your primary Google Gemini API key. |
| `GROQ_API_KEY` | *optional* | Secondary API key used for failover. |
| `FRIDAY_MODEL` | `gemini-2.5-flash` | The primary LLM model utilized by the agent. |
| `FRIDAY_LOG_LEVEL` | `INFO` | The verbosity level for application logging. |
| `FRIDAY_AUTO_APPROVE`| `false` | Bypasses safety prompts when set to true. |

---

## 🛠️ Development & Contributing

We welcome contributions! Please follow the standard development workflow:

```bash
# Run the test suite
pytest

# Check code linting
ruff check friday/

# Automatically format code
ruff format friday/
```

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
