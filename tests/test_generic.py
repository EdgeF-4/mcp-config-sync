"""Tests for the generic mcpServers target."""

from mcp_config_sync.converters.generic import GenericConverter


def convert(servers: dict):
    return GenericConverter().convert({"version": "1", "servers": servers})


def test_top_level_key_is_mcp_servers():
    result = convert({"fs": {"type": "stdio", "command": "npx"}})
    assert set(result.config) == {"mcpServers"}


def test_stdio_keeps_type_and_cwd():
    result = convert(
        {
            "fs": {
                "type": "stdio",
                "command": "npx",
                "args": ["-y", "server"],
                "env": {"K": "v"},
                "cwd": "/work",
            }
        }
    )
    assert result.config["mcpServers"]["fs"] == {
        "type": "stdio",
        "command": "npx",
        "args": ["-y", "server"],
        "env": {"K": "v"},
        "cwd": "/work",
    }


def test_remote_keeps_type_url_headers():
    result = convert(
        {
            "events": {"type": "sse", "url": "https://mcp.example.com/sse"},
            "api": {
                "type": "http",
                "url": "https://mcp.example.com",
                "headers": {"Authorization": "Bearer t"},
            },
        }
    )
    assert result.config["mcpServers"]["events"]["type"] == "sse"
    assert result.config["mcpServers"]["api"]["headers"] == {"Authorization": "Bearer t"}


def test_nothing_is_dropped_so_no_warnings():
    result = convert(
        {
            "fs": {"type": "stdio", "command": "npx", "cwd": "/work"},
            "api": {"type": "http", "url": "https://mcp.example.com"},
        }
    )
    assert result.warnings == []


def test_full_round_trip_is_lossless():
    canonical = {
        "version": "1",
        "servers": {
            "fs": {
                "type": "stdio",
                "command": "npx",
                "args": ["-y", "server"],
                "env": {"LOG_LEVEL": "info"},
                "cwd": "/work",
            },
            "api": {
                "type": "http",
                "url": "https://mcp.example.com/v1",
                "headers": {"Authorization": "Bearer token"},
            },
            "events": {"type": "sse", "url": "https://mcp.example.com/sse"},
        },
    }
    converter = GenericConverter()
    result = converter.to_canonical(converter.convert(canonical).config)
    assert result.canonical == canonical
    assert result.warnings == []
