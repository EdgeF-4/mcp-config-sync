"""Guard the shipped example file and exercise the full path through it."""

import json
import os

from mcp_config_sync.converters.claude_desktop import ClaudeDesktopConverter
from mcp_config_sync.converters.cursor import CursorConverter
from mcp_config_sync.converters.generic import GenericConverter
from mcp_config_sync.converters.vscode import VSCodeConverter
from mcp_config_sync.converters.windsurf import WindsurfConverter
from mcp_config_sync.converters.zed import ZedConverter
from mcp_config_sync.registry import available_clients, get_converter
from mcp_config_sync.validate import validate_canonical


def load_example(repo_root: str) -> dict:
    path = os.path.join(repo_root, "config.example.json")
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def test_example_config_is_valid(repo_root):
    assert validate_canonical(load_example(repo_root)) == []


def test_example_converts_to_claude_desktop(repo_root):
    config = load_example(repo_root)
    result = ClaudeDesktopConverter().convert(config)
    servers = result.config["mcpServers"]
    # The two stdio servers carry over, the remote one is skipped with a warning.
    assert set(servers) == {"filesystem", "fetch"}
    assert any("company-api" in warning for warning in result.warnings)


def test_example_converts_to_vscode(repo_root):
    config = load_example(repo_root)
    result = VSCodeConverter().convert(config)
    servers = result.config["servers"]
    assert set(servers) == {"filesystem", "fetch", "company-api"}
    assert servers["company-api"]["type"] == "http"
    assert servers["filesystem"]["type"] == "stdio"


def test_example_converts_to_cursor(repo_root):
    result = CursorConverter().convert(load_example(repo_root))
    servers = result.config["mcpServers"]
    assert set(servers) == {"filesystem", "fetch", "company-api"}
    assert servers["company-api"] == {"url": "https://mcp.example.com/v1",
                                      "headers": {"Authorization": "Bearer REPLACE_WITH_YOUR_TOKEN"}}


def test_example_converts_to_windsurf(repo_root):
    result = WindsurfConverter().convert(load_example(repo_root))
    servers = result.config["mcpServers"]
    assert set(servers) == {"filesystem", "fetch", "company-api"}
    assert "serverUrl" in servers["company-api"]


def test_example_converts_to_zed(repo_root):
    result = ZedConverter().convert(load_example(repo_root))
    servers = result.config["context_servers"]
    # The remote server is skipped; the two local ones carry over.
    assert set(servers) == {"filesystem", "fetch"}
    assert servers["filesystem"]["source"] == "custom"
    assert any("company-api" in warning for warning in result.warnings)


def test_example_converts_to_generic(repo_root):
    result = GenericConverter().convert(load_example(repo_root))
    servers = result.config["mcpServers"]
    assert set(servers) == {"filesystem", "fetch", "company-api"}
    assert servers["company-api"]["type"] == "http"
    assert servers["filesystem"]["type"] == "stdio"


def test_every_registered_client_round_trips_a_stdio_server(repo_root):
    # A plain stdio server (no cwd) is something every client can express, so
    # exporting then importing it should come back unchanged for all of them.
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
    for client_id in available_clients():
        converter = get_converter(client_id)
        back = converter.to_canonical(converter.convert(canonical).config)
        assert back.canonical == canonical, client_id
