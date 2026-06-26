"""Tests for the VS Code converter."""

from mcp_config_sync.converters.vscode import VSCodeConverter


def convert(servers: dict):
    canonical = {"version": "1", "servers": servers}
    return VSCodeConverter().convert(canonical)


def test_top_level_key_is_servers():
    result = convert({"fs": {"type": "stdio", "command": "npx"}})
    assert set(result.config) == {"servers"}


def test_stdio_keeps_type_and_fields():
    result = convert(
        {
            "fs": {
                "type": "stdio",
                "command": "npx",
                "args": ["-y", "server"],
                "env": {"LOG_LEVEL": "info"},
                "cwd": "/work",
            }
        }
    )
    assert result.config["servers"]["fs"] == {
        "type": "stdio",
        "command": "npx",
        "args": ["-y", "server"],
        "env": {"LOG_LEVEL": "info"},
        "cwd": "/work",
    }


def test_http_maps_url_and_headers():
    result = convert(
        {
            "api": {
                "type": "http",
                "url": "https://mcp.example.com/v1",
                "headers": {"Authorization": "Bearer token"},
            }
        }
    )
    assert result.config["servers"]["api"] == {
        "type": "http",
        "url": "https://mcp.example.com/v1",
        "headers": {"Authorization": "Bearer token"},
    }


def test_sse_type_is_preserved():
    result = convert({"events": {"type": "sse", "url": "https://mcp.example.com/sse"}})
    assert result.config["servers"]["events"]["type"] == "sse"


def test_remote_servers_are_not_skipped():
    result = convert(
        {
            "fs": {"type": "stdio", "command": "npx"},
            "api": {"type": "http", "url": "https://mcp.example.com"},
        }
    )
    assert set(result.config["servers"]) == {"fs", "api"}
    assert result.warnings == []
