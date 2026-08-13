"""Tests for the Claude Desktop converter."""

from mcp_config_sync.converters.claude_desktop import ClaudeDesktopConverter


def convert(servers: dict):
    canonical = {"version": "1", "servers": servers}
    return ClaudeDesktopConverter().convert(canonical)


def test_top_level_key_is_mcp_servers():
    result = convert({"fs": {"type": "stdio", "command": "npx"}})
    assert set(result.config) == {"mcpServers"}


def test_stdio_maps_command_args_env():
    result = convert(
        {
            "fs": {
                "type": "stdio",
                "command": "npx",
                "args": ["-y", "server"],
                "env": {"LOG_LEVEL": "info"},
            }
        }
    )
    assert result.config["mcpServers"]["fs"] == {
        "command": "npx",
        "args": ["-y", "server"],
        "env": {"LOG_LEVEL": "info"},
    }
    assert result.warnings == []


def test_stdio_drops_type_field():
    result = convert({"fs": {"type": "stdio", "command": "npx"}})
    assert "type" not in result.config["mcpServers"]["fs"]


def test_cwd_is_dropped_with_warning():
    result = convert({"fs": {"type": "stdio", "command": "npx", "cwd": "/tmp"}})
    assert "cwd" not in result.config["mcpServers"]["fs"]
    assert any("cwd" in w for w in result.warnings)
    assert all("choose a target" in w.lower() for w in result.warnings)


def test_remote_server_is_skipped_with_warning():
    result = convert(
        {
            "fs": {"type": "stdio", "command": "npx"},
            "api": {"type": "http", "url": "https://mcp.example.com"},
        }
    )
    assert "api" not in result.config["mcpServers"]
    assert "fs" in result.config["mcpServers"]
    assert any("api" in w for w in result.warnings)
    assert all("then retry" in w for w in result.warnings)


def test_optional_fields_are_omitted_when_absent():
    result = convert({"fs": {"type": "stdio", "command": "npx"}})
    assert result.config["mcpServers"]["fs"] == {"command": "npx"}
