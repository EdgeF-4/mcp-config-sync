"""Tests for the command line interface."""

import json
import os
import stat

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
    if os.name == "posix":
        assert stat.S_IMODE(os.stat(out).st_mode) == 0o600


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


def test_sync_outputs_are_private(tmp_path):
    path = write_config(str(tmp_path / "config.json"), good_config())
    out_dir = str(tmp_path / "dist")
    assert main(
        ["sync", "--config", path, "--client", "generic", "--out-dir", out_dir]
    ) == 0
    output = os.path.join(out_dir, "generic", "mcpServers.json")
    if os.name == "posix":
        assert stat.S_IMODE(os.stat(output).st_mode) == 0o600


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


def test_transfer_prints_target_config(tmp_path, capsys):
    client = {"mcpServers": {"fs": {"command": "npx", "args": ["-y", "server"]}}}
    path = write_config(str(tmp_path / "cursor.json"), client)
    code = main(["transfer", "--from", "cursor", "--to", "vscode", "--in", path])
    assert code == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["servers"]["fs"]["type"] == "stdio"


def test_transfer_writes_file(tmp_path):
    client = {"mcpServers": {"fs": {"command": "npx"}}}
    path = write_config(str(tmp_path / "cursor.json"), client)
    out = str(tmp_path / "zed.json")
    code = main(
        ["transfer", "--from", "cursor", "--to", "zed", "--in", path, "--out", out]
    )
    assert code == 0
    parsed = json.loads(open(out, encoding="utf-8").read())
    assert "context_servers" in parsed


def test_transfer_invalid_source_returns_error(tmp_path, capsys):
    client = {"mcpServers": {"x": {"note": "nothing usable"}}}
    path = write_config(str(tmp_path / "cursor.json"), client)
    code = main(["transfer", "--from", "cursor", "--to", "vscode", "--in", path])
    assert code == 1
    assert "valid canonical" in capsys.readouterr().err


def test_merge_combines_files(tmp_path, capsys):
    a = write_config(
        str(tmp_path / "a.json"),
        {"version": "1", "servers": {"fs": {"type": "stdio", "command": "npx"}}},
    )
    b = write_config(
        str(tmp_path / "b.json"),
        {
            "version": "1",
            "servers": {"api": {"type": "http", "url": "https://mcp.example.com"}},
        },
    )
    assert main(["merge", a, b]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert set(parsed["servers"]) == {"fs", "api"}


def test_merge_conflict_returns_error(tmp_path, capsys):
    server = {"version": "1", "servers": {"fs": {"type": "stdio", "command": "npx"}}}
    a = write_config(str(tmp_path / "a.json"), server)
    b = write_config(str(tmp_path / "b.json"), server)
    assert main(["merge", a, b]) == 1
    assert "more than one source" in capsys.readouterr().err


def test_merge_last_wins(tmp_path, capsys):
    a = write_config(
        str(tmp_path / "a.json"),
        {"version": "1", "servers": {"fs": {"type": "stdio", "command": "npx"}}},
    )
    b = write_config(
        str(tmp_path / "b.json"),
        {"version": "1", "servers": {"fs": {"type": "stdio", "command": "uvx"}}},
    )
    assert main(["merge", a, b, "--on-conflict", "last"]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["servers"]["fs"]["command"] == "uvx"


def test_list_clients(capsys):
    assert main(["list-clients"]) == 0
    out = capsys.readouterr().out
    for client_id in ("claude-desktop", "vscode", "cursor", "windsurf", "zed", "generic"):
        assert client_id in out


def test_no_subcommand_prints_help(capsys):
    assert main([]) == 1
