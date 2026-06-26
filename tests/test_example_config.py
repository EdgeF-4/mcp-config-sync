"""Guard the shipped example file and exercise the full path through it."""

import json
import os

from mcp_config_sync.converters.claude_desktop import ClaudeDesktopConverter
from mcp_config_sync.converters.vscode import VSCodeConverter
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
