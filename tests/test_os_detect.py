"""Tests for utils/os_detect.py."""

import platform
from friday.utils.os_detect import detect_os, OSInfo


def test_detect_os_returns_os_info():
    """detect_os() should return a valid OSInfo for Linux/macOS."""
    info = detect_os()
    assert isinstance(info, OSInfo)
    assert info.name in ("linux", "darwin")


def test_os_info_properties():
    """OSInfo boolean properties should match the name."""
    info = detect_os()
    if info.name == "linux":
        assert info.is_linux is True
        assert info.is_macos is False
    elif info.name == "darwin":
        assert info.is_linux is False
        assert info.is_macos is True


def test_os_info_open_command():
    """open_command should be xdg-open on Linux, open on macOS."""
    info = detect_os()
    if info.name == "linux":
        assert info.open_command == "xdg-open"
    else:
        assert info.open_command == "open"


def test_os_info_summary():
    """summary() should return a non-empty string."""
    info = detect_os()
    s = info.summary()
    assert len(s) > 10
    assert info.name in s


def test_agent_instruction_block():
    """agent_instruction_block() should produce Markdown with OS details."""
    info = detect_os()
    block = info.agent_instruction_block()
    assert "Operating System" in block
    assert info.open_command in block


def test_os_info_is_frozen():
    """OSInfo should be immutable."""
    info = detect_os()
    try:
        info.name = "windows"  # type: ignore
        assert False, "Should have raised"
    except AttributeError:
        pass  # Expected for frozen dataclass
