"""Tests for the Windsurf converter."""

from mcp_config_sync.converters.windsurf import WindsurfConverter


def convert(servers: dict):
    return WindsurfConverter().convert({"version": "1", "servers": servers})


def test_top_level_key_is_mcp_servers():
    result = convert({"fs": {"type": "stdio", "command": "npx"}})
    assert set(result.config) == {"mcpServers"}


def test_stdio_maps_command_args_env():
    result = convert(
        {"fs": {"type": "stdio", "command": "npx", "args": ["-y", "server"]}}
    )
    assert result.config["mcpServers"]["fs"] == {
        "command": "npx",
        "args": ["-y", "server"],
    }


def test_remote_uses_server_url_field():
    result = convert(
        {
            "api": {
                "type": "http",
                "url": "https://mcp.example.com/mcp",
                "headers": {"API_KEY": "v"},
            }
        }
    )
    entry = result.config["mcpServers"]["api"]
    assert entry == {"serverUrl": "https://mcp.example.com/mcp", "headers": {"API_KEY": "v"}}
    assert "url" not in entry


def test_cwd_is_dropped_with_warning():
    result = convert({"fs": {"type": "stdio", "command": "npx", "cwd": "/work"}})
    assert "cwd" not in result.config["mcpServers"]["fs"]
    assert any("cwd" in w for w in result.warnings)
    assert all("choose a target" in w.lower() for w in result.warnings)


def test_imports_server_url_as_remote():
    client = {"mcpServers": {"api": {"serverUrl": "https://mcp.example.com/mcp"}}}
    result = WindsurfConverter().to_canonical(client)
    assert result.canonical["servers"]["api"] == {
        "type": "http",
        "url": "https://mcp.example.com/mcp",
    }
    assert any("assumed" in w for w in result.warnings)
    assert all("before deploying" in w for w in result.warnings)


def test_stdio_round_trip_is_lossless():
    canonical = {
        "version": "1",
        "servers": {
            "fs": {
                "type": "stdio",
                "command": "npx",
                "args": ["-y", "server"],
                "env": {"K": "v"},
            }
        },
    }
    converter = WindsurfConverter()
    back = converter.to_canonical(converter.convert(canonical).config)
    assert back.canonical == canonical
