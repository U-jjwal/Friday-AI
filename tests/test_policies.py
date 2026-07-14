"""Tests for agent/policies.py."""

import pytest
from unittest.mock import patch, ANY
from friday.config import FridayConfig


def _make_config(auto_approve: bool = False):
    return FridayConfig(
        gemini_api_key="test-key",
        groq_api_key="",
        model="gemini-2.5-flash",
        groq_model="llama-3.3-70b-versatile",
        log_level="WARNING",
        log_file="/dev/null",
        theme="dark",
        accent_color="#7C3AED",
        auto_approve=auto_approve,
    )


def test_build_policies_default():
    """Default policies should include ask_user for dangerous tools."""
    with patch("friday.agent.policies.allow") as mock_allow, \
         patch("friday.agent.policies.ask_user") as mock_ask, \
         patch("friday.agent.policies.deny"):
        from friday.agent.policies import build_policies
        config = _make_config(auto_approve=False)
        policies = build_policies(config)
        assert len(policies) > 0
        # ask_user should be called for run_shell
        mock_ask.assert_any_call("run_shell", handler=ANY)


def test_build_policies_auto_approve():
    """Auto-approve mode should use allow for everything."""
    with patch("friday.agent.policies.allow") as mock_allow, \
         patch("friday.agent.policies.ask_user"), \
         patch("friday.agent.policies.deny"):
        from friday.agent.policies import build_policies
        config = _make_config(auto_approve=True)
        policies = build_policies(config)
        assert len(policies) > 0
