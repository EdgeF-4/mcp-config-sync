"""Tests for the command line interface."""

import json
import os

from mcp_config_sync.cli import main


def write_config(path: str, config: dict) -> str:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(config, handle)
    return path


def good_config() -> dict:
    return {
        "version": "1",
        "servers": {
            "fs": {"type": "stdio", "command": "npx", "args": ["-y", "server"]},
            "api": {"type": "http", "url": "https://mcp.example.com/v1"},
        },
    }


def test_validate_ok(tmp_path, capsys):
    path = write_config(str(tmp_path / "config.json"), good_config())
    assert main(["validate", "--config", path]) == 0
    assert "is valid" in capsys.readouterr().out


def test_validate_reports_errors(tmp_path, capsys):
    bad = {"version": "1", "servers": {"x": {"type": "stdio"}}}
    path = write_config(str(tmp_path / "config.json"), bad)
    assert main(["validate", "--config", path]) == 1
    assert "command" in capsys.readouterr().err


def test_validate_missing_file_returns_error():
    assert main(["validate", "--config", "/no/such/file.json"]) == 1


def test_convert_prints_client_config(tmp_path, capsys):
    path = write_config(str(tmp_path / "config.json"), good_config())
    assert main(["convert", "--client", "claude-desktop", "--config", path]) == 0
    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert "mcpServers" in parsed
    assert "fs" in parsed["mcpServers"]


def test_convert_writes_file(tmp_path):
    path = write_config(str(tmp_path / "config.json"), good_config())
    out = str(tmp_path / "vscode.json")
    assert main(["convert", "--client", "vscode", "--config", path, "--out", out]) == 0
    parsed = json.loads(open(out, encoding="utf-8").read())
    assert "servers" in parsed


def test_convert_unknown_client_returns_error(tmp_path):
    path = write_config(str(tmp_path / "config.json"), good_config())
    assert main(["convert", "--client", "emacs", "--config", path]) == 1


def test_sync_writes_every_client(tmp_path):
    path = write_config(str(tmp_path / "config.json"), good_config())
    out_dir = str(tmp_path / "dist")
    assert main(["sync", "--config", path, "--out-dir", out_dir]) == 0
    claude = os.path.join(out_dir, "claude-desktop", "claude_desktop_config.json")
    vscode = os.path.join(out_dir, "vscode", "mcp.json")
    assert os.path.exists(claude)
    assert os.path.exists(vscode)


def test_import_prints_canonical(tmp_path, capsys):
    client = {"mcpServers": {"fs": {"command": "npx", "args": ["-y", "server"]}}}
    path = write_config(str(tmp_path / "claude_desktop_config.json"), client)
    assert main(["import", "--client", "claude-desktop", "--in", path]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["version"] == "1"
    assert parsed["servers"]["fs"]["type"] == "stdio"


def test_import_writes_file(tmp_path):
    client = {"servers": {"api": {"type": "http", "url": "https://mcp.example.com"}}}
    path = write_config(str(tmp_path / "mcp.json"), client)
    out = str(tmp_path / "config.json")
    assert main(["import", "--client", "vscode", "--in", path, "--out", out]) == 0
    parsed = json.loads(open(out, encoding="utf-8").read())
    assert parsed["servers"]["api"]["type"] == "http"


def test_import_unknown_client_returns_error(tmp_path):
    path = write_config(str(tmp_path / "x.json"), {"mcpServers": {}})
    assert main(["import", "--client", "emacs", "--in", path]) == 1


def test_import_missing_file_returns_error():
    assert main(["import", "--client", "vscode", "--in", "/no/such/file.json"]) == 1


def test_list_clients(capsys):
    assert main(["list-clients"]) == 0
    out = capsys.readouterr().out
    for client_id in ("claude-desktop", "vscode", "cursor", "windsurf", "zed", "generic"):
        assert client_id in out


def test_no_subcommand_prints_help(capsys):
    assert main([]) == 1
