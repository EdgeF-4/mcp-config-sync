"""Tests for the Zed converter."""

from mcp_config_sync.converters.zed import ZedConverter


def convert(servers: dict):
    return ZedConverter().convert({"version": "1", "servers": servers})


def test_top_level_key_is_context_servers():
    result = convert({"fs": {"type": "stdio", "command": "npx"}})
    assert set(result.config) == {"context_servers"}


def test_stdio_marks_source_custom():
    result = convert(
        {"fs": {"type": "stdio", "command": "npx", "args": ["-y", "server"]}}
    )
    assert result.config["context_servers"]["fs"] == {
        "source": "custom",
        "command": "npx",
        "args": ["-y", "server"],
    }


def test_remote_is_skipped_with_warning():
    result = convert(
        {
            "fs": {"type": "stdio", "command": "npx"},
            "api": {"type": "http", "url": "https://mcp.example.com"},
        }
    )
    assert "api" not in result.config["context_servers"]
    assert "fs" in result.config["context_servers"]
    assert any("api" in w for w in result.warnings)


def test_cwd_is_dropped_with_warning():
    result = convert({"fs": {"type": "stdio", "command": "npx", "cwd": "/work"}})
    assert "cwd" not in result.config["context_servers"]["fs"]
    assert any("cwd" in w for w in result.warnings)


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
