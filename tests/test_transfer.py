"""Tests for the transfer operation (one client's file straight to another's)."""

import pytest

from mcp_config_sync.operations import TransferError, transfer


def test_transfer_claude_desktop_to_vscode():
    client = {"mcpServers": {"fs": {"command": "npx", "args": ["-y", "server"]}}}
    result = transfer("claude-desktop", "vscode", client)
    assert result.config["servers"]["fs"] == {
        "type": "stdio",
        "command": "npx",
        "args": ["-y", "server"],
    }


def test_transfer_cursor_to_zed_keeps_remote():
    client = {
        "mcpServers": {
            "fs": {"command": "npx"},
            "api": {"url": "https://mcp.example.com"},
        }
    }
    result = transfer("cursor", "zed", client)
    assert set(result.config["context_servers"]) == {"fs", "api"}
    assert result.config["context_servers"]["api"] == {
        "url": "https://mcp.example.com"
    }
    assert any("assumed" in warning for warning in result.warnings)
    assert all("before deploying" in warning for warning in result.warnings)


def test_transfer_collects_warnings_from_both_halves():
    # cursor import assumes http for a bare url (import warning), and the claude
    # desktop export then skips that remote (export warning).
    client = {
        "mcpServers": {
            "fs": {"command": "npx"},
            "api": {"url": "https://mcp.example.com"},
        }
    }
    result = transfer("cursor", "claude-desktop", client)
    assert any("assumed" in w for w in result.warnings)
    assert any("skipped" in w for w in result.warnings)


def test_transfer_windsurf_remote_to_generic_is_typed():
    client = {"mcpServers": {"api": {"serverUrl": "https://mcp.example.com/mcp"}}}
    result = transfer("windsurf", "generic", client)
    assert result.config["mcpServers"]["api"] == {
        "type": "http",
        "url": "https://mcp.example.com/mcp",
    }


def test_transfer_raises_when_source_is_unusable():
    # No entry carries a command or a url, so no server survives import and the
    # intermediate canonical is invalid.
    client = {"mcpServers": {"x": {"note": "nothing usable here"}}}
    with pytest.raises(TransferError) as info:
        transfer("cursor", "vscode", client)
    assert info.value.issues


def test_transfer_wraps_malformed_source_as_actionable_error():
    with pytest.raises(TransferError) as info:
        transfer("generic", "vscode", [])
    assert "then retry" in str(info.value.issues[0])
