"""Tests for the command line interface."""

import errno
import json
import os
import stat

import pytest

import mcp_config_sync.cli as cli_module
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


def test_validate_missing_file_returns_actionable_error(capsys):
    assert main(["validate", "--config", "/no/such/file.json"]) == 1
    assert "Check the path or create the file, then retry" in capsys.readouterr().err


def test_validate_invalid_json_returns_actionable_error(tmp_path, capsys):
    path = tmp_path / "broken.json"
    path.write_text('{"version":', encoding="utf-8")
    assert main(["validate", "--config", str(path)]) == 1
    assert "Fix the JSON near line" in capsys.readouterr().err


def test_validate_directory_returns_actionable_error(tmp_path, capsys):
    assert main(["validate", "--config", str(tmp_path)]) == 1
    assert "Choose a JSON file path, then retry" in capsys.readouterr().err


def test_validate_non_utf8_file_returns_actionable_error(tmp_path, capsys):
    path = tmp_path / "binary.json"
    path.write_bytes(b"\xff\xfe")
    assert main(["validate", "--config", str(path)]) == 1
    assert "Convert it to UTF-8 JSON, then retry" in capsys.readouterr().err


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


def test_convert_unknown_client_returns_actionable_error(tmp_path, capsys):
    path = write_config(str(tmp_path / "config.json"), good_config())
    assert main(["convert", "--client", "emacs", "--config", path]) == 1
    assert "list-clients" in capsys.readouterr().err


def test_sync_writes_every_client(tmp_path):
    path = write_config(str(tmp_path / "config.json"), good_config())
    out_dir = str(tmp_path / "dist")
    assert main(["sync", "--config", path, "--out-dir", out_dir]) == 0
    claude = os.path.join(out_dir, "claude-desktop", "claude_desktop_config.json")
    vscode = os.path.join(out_dir, "vscode", "mcp.json")
    assert os.path.exists(claude)
    assert os.path.exists(vscode)


def test_sync_and_check_share_generated_default(tmp_path, monkeypatch, capsys):
    path = write_config(str(tmp_path / "config.json"), good_config())
    monkeypatch.chdir(tmp_path)

    assert main(["sync", "--config", path, "--client", "generic"]) == 0
    capsys.readouterr()
    assert (tmp_path / "generated" / "generic" / "mcpServers.json").exists()
    assert main(["check", "--config", path, "--client", "generic"]) == 0
    assert "current generated/generic/mcpServers.json" in capsys.readouterr().out


def test_sync_outputs_are_private(tmp_path):
    path = write_config(str(tmp_path / "config.json"), good_config())
    out_dir = str(tmp_path / "dist")
    assert main(
        ["sync", "--config", path, "--client", "generic", "--out-dir", out_dir]
    ) == 0
    output = os.path.join(out_dir, "generic", "mcpServers.json")
    if os.name == "posix":
        assert stat.S_IMODE(os.stat(output).st_mode) == 0o600


def test_check_reports_missing_then_current_output(tmp_path, capsys):
    path = write_config(str(tmp_path / "config.json"), good_config())
    out_dir = str(tmp_path / "dist")
    args = ["--config", path, "--client", "generic", "--out-dir", out_dir]

    assert main(["check", *args]) == 1
    missing = capsys.readouterr().out
    assert "missing" in missing
    assert "mcp-config-sync sync" in missing

    assert main(["sync", *args]) == 0
    capsys.readouterr()
    assert main(["check", *args]) == 0
    assert "current" in capsys.readouterr().out


def test_check_quotes_repair_paths_with_spaces(tmp_path, capsys):
    path = write_config(str(tmp_path / "source config.json"), good_config())
    out_dir = str(tmp_path / "generated files")

    assert main(
        ["check", "--config", path, "--client", "generic", "--out-dir", out_dir]
    ) == 1
    message = capsys.readouterr().out
    assert f"--out-dir '{out_dir}'" in message
    assert f"--config '{path}'" in message


def test_check_reports_stale_output_with_fix(tmp_path, capsys):
    path = write_config(str(tmp_path / "config.json"), good_config())
    out_dir = str(tmp_path / "dist")
    args = ["--config", path, "--client", "generic", "--out-dir", out_dir]
    assert main(["sync", *args]) == 0
    capsys.readouterr()

    output = tmp_path / "dist" / "generic" / "mcpServers.json"
    output.write_text("{}\n", encoding="utf-8")
    assert main(["check", *args]) == 1
    message = capsys.readouterr().out
    assert "stale" in message
    assert "mcp-config-sync sync" in message


def test_check_reports_non_utf8_output_with_fix(tmp_path, capsys):
    path = write_config(str(tmp_path / "config.json"), good_config())
    out_dir = str(tmp_path / "dist")
    args = ["--config", path, "--client", "generic", "--out-dir", out_dir]
    assert main(["sync", *args]) == 0
    capsys.readouterr()

    output = tmp_path / "dist" / "generic" / "mcpServers.json"
    output.write_bytes(b"\xff\xfe")
    assert main(["check", *args]) == 1
    error = capsys.readouterr().err
    assert "is not UTF-8 text" in error
    assert "to replace it with generated JSON" in error


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits only")
def test_check_reports_unsafe_permissions_with_fix(tmp_path, capsys):
    path = write_config(str(tmp_path / "config.json"), good_config())
    out_dir = str(tmp_path / "dist")
    args = ["--config", path, "--client", "generic", "--out-dir", out_dir]
    assert main(["sync", *args]) == 0
    capsys.readouterr()

    output = tmp_path / "dist" / "generic" / "mcpServers.json"
    os.chmod(output, 0o644)
    assert main(["check", *args]) == 1
    assert f"chmod 600 {output}" in capsys.readouterr().out


def test_convert_write_failure_is_actionable_and_preserves_directory(
    tmp_path, capsys
):
    path = write_config(str(tmp_path / "config.json"), good_config())
    output_directory = tmp_path / "already-a-directory"
    output_directory.mkdir()

    assert main(
        [
            "convert",
            "--client",
            "generic",
            "--config",
            path,
            "--out",
            str(output_directory),
        ]
    ) == 1
    error = capsys.readouterr().err
    assert "Choose a file path instead of a directory, then retry" in error
    assert output_directory.is_dir()


def test_sync_partial_write_failure_names_safe_recovery(tmp_path, capsys, monkeypatch):
    path = write_config(str(tmp_path / "config.json"), good_config())
    out_dir = str(tmp_path / "dist")
    real_write = cli_module._write_file
    calls = 0

    def fail_second_write(target, text):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError(errno.ENOSPC, "No space left on device")
        real_write(target, text)

    monkeypatch.setattr(cli_module, "_write_file", fail_second_write)
    code = main(
        [
            "sync",
            "--config",
            path,
            "--client",
            "generic",
            "--client",
            "vscode",
            "--out-dir",
            out_dir,
        ]
    )

    assert code == 1
    error = capsys.readouterr().err
    assert "Free disk space or choose another output directory, then retry" in error
    assert "1 file(s) were written before sync stopped" in error
    assert os.path.exists(os.path.join(out_dir, "generic", "mcpServers.json"))
    assert not os.path.exists(os.path.join(out_dir, "vscode", "mcp.json"))


def test_atomic_write_preserves_previous_file_when_replace_fails(
    tmp_path, monkeypatch
):
    output = tmp_path / "config.json"
    output.write_text("previous\n", encoding="utf-8")

    def fail_replace(source, target):
        raise OSError(errno.EIO, "Input/output error")

    monkeypatch.setattr(cli_module.os, "replace", fail_replace)
    with pytest.raises(OSError):
        cli_module._write_file(str(output), "replacement\n")

    assert output.read_text(encoding="utf-8") == "previous\n"
    assert list(tmp_path.iterdir()) == [output]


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


def test_import_rejects_non_object_source_with_fix(tmp_path, capsys):
    path = tmp_path / "client.json"
    path.write_text("[]", encoding="utf-8")
    assert main(["import", "--client", "generic", "--in", str(path)]) == 1
    assert (
        "Replace its server map with a JSON object, then retry"
        in capsys.readouterr().err
    )


def test_import_rejects_empty_result_without_writing(tmp_path, capsys):
    path = write_config(str(tmp_path / "client.json"), {})
    output = tmp_path / "canonical.json"
    assert main(
        ["import", "--client", "generic", "--in", path, "--out", str(output)]
    ) == 1
    error = capsys.readouterr().err
    assert "did not produce a valid canonical config" in error
    assert "add at least one server definition" in error
    assert "then retry" in error
    assert not output.exists()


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


def test_transfer_non_object_source_returns_actionable_error(tmp_path, capsys):
    path = tmp_path / "client.json"
    path.write_text("[]", encoding="utf-8")
    code = main(["transfer", "--from", "generic", "--to", "vscode", "--in", str(path)])
    assert code == 1
    error = capsys.readouterr().err
    assert "replace the source server map with a JSON object, then retry" in error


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
    assert "choose a command" in capsys.readouterr().err


@pytest.mark.parametrize(
    "arguments, recovery_command",
    [
        (["not-a-command"], "mcp-config-sync --help"),
        (["--not-an-option"], "mcp-config-sync --help"),
        (["convert"], "mcp-config-sync convert --help"),
        (["import", "--client", "generic"], "mcp-config-sync import --help"),
        (["transfer", "--from", "generic"], "mcp-config-sync transfer --help"),
    ],
)
def test_argument_errors_name_the_recovery_command(
    arguments, recovery_command, capsys
):
    with pytest.raises(SystemExit) as exc:
        main(arguments)

    assert exc.value.code == 2
    error = capsys.readouterr().err
    assert recovery_command in error
    assert "correct the arguments, then retry" in error


def test_validation_summary_names_the_next_action(tmp_path, capsys):
    bad = {"version": "1", "servers": {"x": {"type": "stdio"}}}
    path = write_config(str(tmp_path / "config.json"), bad)

    assert main(["validate", "--config", path]) == 1
    assert "Fix the entries listed below" in capsys.readouterr().err
