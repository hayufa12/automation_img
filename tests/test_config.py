import os
import pytest
from backend.config import Settings


def test_settings_default_values():
    """SETUP-01: Settings defaults to cdp_port=9222, output_dir='./output'"""
    s = Settings(_env_file=None)
    assert s.cdp_port == 9222
    assert s.output_dir == "./output"


def test_settings_reads_from_env(tmp_path, monkeypatch):
    """SETUP-01: Settings reads CDP_PORT from environment"""
    monkeypatch.setenv("CDP_PORT", "9333")
    monkeypatch.setenv("OUTPUT_DIR", "/custom/output")
    s = Settings(_env_file=None)
    assert s.cdp_port == 9333
    assert s.output_dir == "/custom/output"


def test_settings_cdp_port_is_int():
    """SETUP-01: cdp_port is validated as integer"""
    s = Settings(_env_file=None)
    assert isinstance(s.cdp_port, int)


def test_settings_claude_automation_config_dir_has_default():
    """claude_automation_config_dir defaults to a path under the user's home dir."""
    from pathlib import Path
    s = Settings(_env_file=None)
    assert "claude-automation" in s.claude_automation_config_dir
    # Must be an absolute path string
    assert Path(s.claude_automation_config_dir).is_absolute()


def test_settings_claude_automation_config_dir_overridable(monkeypatch):
    """claude_automation_config_dir can be overridden via environment variable."""
    monkeypatch.setenv("CLAUDE_AUTOMATION_CONFIG_DIR", "/custom/claude-config")
    s = Settings(_env_file=None)
    assert s.claude_automation_config_dir == "/custom/claude-config"
