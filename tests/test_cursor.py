"""Tests for the Cursor converter."""

from mcp_config_sync.converters.cursor import CursorConverter


def convert(servers: dict):
    return CursorConverter().convert({"version": "1", "servers": servers})


def test_top_level_key_is_mcp_servers():
    result = convert({"fs": {"type": "stdio", "command": "npx"}})
    assert set(result.config) == {"mcpServers"}


def test_stdio_maps_command_args_env_without_type():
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


def test_cwd_is_dropped_with_warning():
    result = convert({"fs": {"type": "stdio", "command": "npx", "cwd": "/work"}})
    assert "cwd" not in result.config["mcpServers"]["fs"]
    assert any("cwd" in w for w in result.warnings)
    assert all("choose a target" in w.lower() for w in result.warnings)


def test_remote_maps_to_url_and_headers():
    result = convert(
        {
            "api": {
                "type": "http",
                "url": "https://mcp.example.com",
                "headers": {"Authorization": "Bearer t"},
            }
        }
    )
    entry = result.config["mcpServers"]["api"]
    assert entry == {"url": "https://mcp.example.com", "headers": {"Authorization": "Bearer t"}}
    assert "type" not in entry


def test_imports_stdio_and_remote():
    client = {
        "mcpServers": {
            "fs": {"command": "npx", "args": ["-y", "server"]},
            "api": {"url": "https://mcp.example.com"},
        }
    }
    result = CursorConverter().to_canonical(client)
    servers = result.canonical["servers"]
    assert servers["fs"]["type"] == "stdio"
    assert servers["api"] == {"type": "http", "url": "https://mcp.example.com"}
    assert any("api" in w and "assumed" in w for w in result.warnings)


def test_stdio_round_trip_is_lossless():
    canonical = {
        "version": "1",
        "servers": {
            "fs": {
                "type": "stdio",
                "command": "npx",
                "args": ["-y", "server"],
                "env": {"LOG_LEVEL": "info"},
            }
        },
    }
    converter = CursorConverter()
    back = converter.to_canonical(converter.convert(canonical).config)
    assert back.canonical == canonical
