"""Tests for tools/shell.py — the central shell execution tool."""

import pytest
from friday.tools.shell import run_shell, set_config, _is_command_denied, _is_command_safe
from friday.utils.os_detect import detect_os


def _make_test_config():
    """Create a minimal config for testing."""
    from friday.config import FridayConfig
    return FridayConfig(
        gemini_api_key="test-key",
        groq_api_key="",
        model="gemini-2.5-flash",
        groq_model="llama-3.3-70b-versatile",
        log_level="WARNING",
        log_file="/dev/null",
        theme="dark",
        accent_color="#7C3AED",
    )


@pytest.fixture(autouse=True)
def _setup_config():
    """Set up config before each test."""
    config = _make_test_config()
    set_config(config)
    yield


def test_run_shell_ls():
    """run_shell should execute ls and return output."""
    result = run_shell("ls")
    assert result  # Should have some output
    assert "DENIED" not in result


def test_run_shell_pwd():
    """run_shell should execute pwd correctly."""
    result = run_shell("pwd")
    assert "/" in result


def test_run_shell_echo():
    """run_shell should capture stdout."""
    result = run_shell("echo hello_friday")
    assert "hello_friday" in result


def test_run_shell_denied_rm_rf():
    """Destructive rm -rf / should be denied."""
    result = run_shell("rm -rf /")
    assert "DENIED" in result


def test_run_shell_denied_mkfs():
    """mkfs should be denied."""
    result = run_shell("mkfs.ext4 /dev/sda")
    assert "DENIED" in result


def test_run_shell_working_directory(tmp_path):
    """run_shell should respect working_directory."""
    result = run_shell("pwd", working_directory=str(tmp_path))
    assert str(tmp_path) in result


def test_run_shell_bad_command():
    """Non-existent command should return error info."""
    result = run_shell("nonexistent_command_xyz_12345")
    assert "failed" in result.lower() or "not found" in result.lower()


def test_is_command_safe():
    """Safe commands should be recognized."""
    assert _is_command_safe("ls")
    assert _is_command_safe("ls -la")
    assert _is_command_safe("pwd")
    assert _is_command_safe("git status")
    assert _is_command_safe("cat file.txt")


def test_is_command_denied():
    """Destructive commands should be caught."""
    assert _is_command_denied("rm -rf /")
    assert _is_command_denied("mkfs.ext4 /dev/sda")
    assert _is_command_denied("dd if=/dev/zero of=/dev/sda")
    assert not _is_command_denied("ls -la")
