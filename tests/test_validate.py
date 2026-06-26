"""Tests for canonical config validation."""

from mcp_config_sync.validate import validate_canonical


def valid_config() -> dict:
    return {
        "version": "1",
        "servers": {
            "filesystem": {
                "type": "stdio",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem", "."],
                "env": {"LOG_LEVEL": "info"},
            },
            "company-api": {
                "type": "http",
                "url": "https://mcp.example.com/v1",
                "headers": {"Authorization": "Bearer token"},
            },
        },
    }


def paths(config) -> set:
    return {issue.path for issue in validate_canonical(config)}


def test_valid_config_has_no_issues():
    assert validate_canonical(valid_config()) == []


def test_root_must_be_object():
    issues = validate_canonical(["not", "an", "object"])
    assert len(issues) == 1
    assert issues[0].path == "$"


def test_missing_version():
    config = valid_config()
    del config["version"]
    assert "version" in paths(config)


def test_wrong_version():
    config = valid_config()
    config["version"] = "2"
    assert "version" in paths(config)


def test_non_string_version():
    config = valid_config()
    config["version"] = 1
    assert "version" in paths(config)


def test_unknown_top_level_key():
    config = valid_config()
    config["extra"] = True
    assert "extra" in paths(config)


def test_missing_servers():
    config = {"version": "1"}
    assert "servers" in paths(config)


def test_servers_not_object():
    config = {"version": "1", "servers": []}
    assert "servers" in paths(config)


def test_empty_servers():
    config = {"version": "1", "servers": {}}
    assert "servers" in paths(config)


def test_bad_server_name():
    config = valid_config()
    config["servers"]["bad name!"] = config["servers"].pop("filesystem")
    assert "servers.bad name!" in paths(config)


def test_server_missing_type():
    config = valid_config()
    del config["servers"]["filesystem"]["type"]
    assert "servers.filesystem.type" in paths(config)


def test_unknown_type():
    config = valid_config()
    config["servers"]["filesystem"]["type"] = "carrier-pigeon"
    assert "servers.filesystem.type" in paths(config)


def test_stdio_missing_command():
    config = valid_config()
    del config["servers"]["filesystem"]["command"]
    assert "servers.filesystem.command" in paths(config)


def test_stdio_empty_command():
    config = valid_config()
    config["servers"]["filesystem"]["command"] = "   "
    assert "servers.filesystem.command" in paths(config)


def test_stdio_args_not_list_of_strings():
    config = valid_config()
    config["servers"]["filesystem"]["args"] = ["ok", 3]
    assert "servers.filesystem.args" in paths(config)


def test_stdio_env_value_not_string():
    config = valid_config()
    config["servers"]["filesystem"]["env"] = {"LOG_LEVEL": 5}
    assert "servers.filesystem.env.LOG_LEVEL" in paths(config)


def test_stdio_rejects_remote_field():
    config = valid_config()
    config["servers"]["filesystem"]["url"] = "https://example.com"
    assert "servers.filesystem.url" in paths(config)


def test_remote_missing_url():
    config = valid_config()
    del config["servers"]["company-api"]["url"]
    assert "servers.company-api.url" in paths(config)


def test_remote_bad_scheme():
    config = valid_config()
    config["servers"]["company-api"]["url"] = "ftp://example.com"
    assert "servers.company-api.url" in paths(config)


def test_remote_headers_not_object():
    config = valid_config()
    config["servers"]["company-api"]["headers"] = "Authorization: Bearer token"
    assert "servers.company-api.headers" in paths(config)


def test_remote_rejects_stdio_field():
    config = valid_config()
    config["servers"]["company-api"]["command"] = "npx"
    assert "servers.company-api.command" in paths(config)


def test_collects_multiple_issues_at_once():
    config = {"version": "9", "servers": {"x": {"type": "stdio"}}}
    found = paths(config)
    assert "version" in found
    assert "servers.x.command" in found
