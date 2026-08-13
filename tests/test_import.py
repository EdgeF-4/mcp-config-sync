"""Tests for reading client files back into the canonical shape (import)."""

from mcp_config_sync.converters.claude_desktop import ClaudeDesktopConverter
from mcp_config_sync.converters.vscode import VSCodeConverter


def test_claude_desktop_imports_stdio():
    client = {
        "mcpServers": {
            "fs": {"command": "npx", "args": ["-y", "server"], "env": {"K": "v"}}
        }
    }
    result = ClaudeDesktopConverter().to_canonical(client)
    assert result.canonical == {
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


def test_claude_desktop_imports_remote_entry_as_http_with_warning():
    client = {"mcpServers": {"api": {"url": "https://mcp.example.com"}}}
    result = ClaudeDesktopConverter().to_canonical(client)
    assert result.canonical["servers"]["api"] == {
        "type": "http",
        "url": "https://mcp.example.com",
    }
    assert any("assumed" in w for w in result.warnings)
    assert all("before deploying" in w for w in result.warnings)


def test_claude_desktop_skips_unreadable_entry():
    client = {"mcpServers": {"broken": {"note": "no command or url"}}}
    result = ClaudeDesktopConverter().to_canonical(client)
    assert "broken" not in result.canonical["servers"]
    assert any("broken" in w for w in result.warnings)
    assert all("then retry" in w for w in result.warnings)


def test_vscode_imports_stdio_and_remote_with_types():
    client = {
        "servers": {
            "fs": {"type": "stdio", "command": "npx", "cwd": "/work"},
            "api": {
                "type": "http",
                "url": "https://mcp.example.com",
                "headers": {"Authorization": "Bearer t"},
            },
            "events": {"type": "sse", "url": "https://mcp.example.com/sse"},
        }
    }
    result = VSCodeConverter().to_canonical(client)
    servers = result.canonical["servers"]
    assert servers["fs"] == {"type": "stdio", "command": "npx", "cwd": "/work"}
    assert servers["api"]["type"] == "http"
    assert servers["api"]["headers"] == {"Authorization": "Bearer t"}
    assert servers["events"]["type"] == "sse"


def test_vscode_warns_about_inputs():
    client = {
        "inputs": [{"id": "token", "type": "promptString"}],
        "servers": {"fs": {"type": "stdio", "command": "npx"}},
    }
    result = VSCodeConverter().to_canonical(client)
    assert any("inputs" in w for w in result.warnings)
    assert all("before deploying" in w for w in result.warnings)


def test_vscode_round_trip_is_lossless():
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
    converter = VSCodeConverter()
    exported = converter.convert(canonical)
    back = converter.to_canonical(exported.config)
    assert back.canonical == canonical


def test_claude_desktop_round_trip_preserves_stdio():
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
    converter = ClaudeDesktopConverter()
    exported = converter.convert(canonical)
    back = converter.to_canonical(exported.config)
    assert back.canonical == canonical
