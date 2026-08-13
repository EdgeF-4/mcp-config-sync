"""Tests for the Zed converter."""

from mcp_config_sync.converters.zed import ZedConverter


def convert(servers: dict):
    return ZedConverter().convert({"version": "1", "servers": servers})


def test_top_level_key_is_context_servers():
    result = convert({"fs": {"type": "stdio", "command": "npx"}})
    assert set(result.config) == {"context_servers"}


def test_stdio_uses_current_flat_shape():
    result = convert(
        {"fs": {"type": "stdio", "command": "npx", "args": ["-y", "server"]}}
    )
    assert result.config["context_servers"]["fs"] == {
        "command": "npx",
        "args": ["-y", "server"],
    }


def test_remote_maps_to_url_and_headers():
    result = convert(
        {
            "fs": {"type": "stdio", "command": "npx"},
            "api": {
                "type": "http",
                "url": "https://mcp.example.com",
                "headers": {"Authorization": "Bearer example"},
            },
        }
    )
    assert result.config["context_servers"]["api"] == {
        "url": "https://mcp.example.com",
        "headers": {"Authorization": "Bearer example"},
    }
    assert "fs" in result.config["context_servers"]
    assert result.warnings == []


def test_cwd_is_dropped_with_warning():
    result = convert({"fs": {"type": "stdio", "command": "npx", "cwd": "/work"}})
    assert "cwd" not in result.config["context_servers"]["fs"]
    assert any("cwd" in w for w in result.warnings)
    assert all("choose a target" in w.lower() for w in result.warnings)


def test_imports_modern_flat_command():
    client = {
        "context_servers": {
            "fs": {"source": "custom", "command": "npx", "args": ["-y", "server"]}
        }
    }
    result = ZedConverter().to_canonical(client)
    assert result.canonical["servers"]["fs"] == {
        "type": "stdio",
        "command": "npx",
        "args": ["-y", "server"],
    }


def test_imports_older_nested_command():
    client = {
        "context_servers": {
            "fs": {
                "command": {
                    "path": "npx",
                    "args": ["-y", "server"],
                    "env": {"K": "v"},
                }
            }
        }
    }
    result = ZedConverter().to_canonical(client)
    assert result.canonical["servers"]["fs"] == {
        "type": "stdio",
        "command": "npx",
        "args": ["-y", "server"],
        "env": {"K": "v"},
    }


def test_imports_remote_url_and_headers():
    client = {
        "context_servers": {
            "api": {
                "url": "https://mcp.example.com",
                "headers": {"Authorization": "Bearer example"},
            }
        }
    }
    result = ZedConverter().to_canonical(client)
    assert result.canonical["servers"]["api"] == {
        "type": "http",
        "url": "https://mcp.example.com",
        "headers": {"Authorization": "Bearer example"},
    }
    assert any("assumed 'http'" in warning for warning in result.warnings)
    assert all("before deploying" in warning for warning in result.warnings)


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
    converter = ZedConverter()
    back = converter.to_canonical(converter.convert(canonical).config)
    assert back.canonical == canonical
