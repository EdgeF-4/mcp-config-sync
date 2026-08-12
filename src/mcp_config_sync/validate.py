"""Validation for the canonical MCP config document.

The validator never raises on bad user data. It collects every problem it can
find and returns a list of :class:`Issue` records, so the CLI can show all of
them at once instead of stopping at the first mistake.
"""

from __future__ import annotations

from dataclasses import dataclass

from .schema import (
    NAME_RE,
    REMOTE_KEYS,
    SCHEMA_VERSION,
    SERVER_TYPES,
    STDIO,
    STDIO_KEYS,
    TOP_LEVEL_KEYS,
)


@dataclass(frozen=True)
class Issue:
    """A single validation problem, located by a dotted path."""

    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


def validate_canonical(config) -> list:
    """Return a list of :class:`Issue`. An empty list means the config is valid."""

    if not isinstance(config, dict):
        return [Issue("$", "use a JSON object at the document root")]

    issues: list = []
    _validate_version(config, issues)
    _validate_top_level_keys(config, issues)
    _validate_servers(config.get("servers"), issues)
    return issues


def _validate_version(config: dict, issues: list) -> None:
    version = config.get("version")
    if version is None:
        issues.append(
            Issue("version", f"add the required field with value {SCHEMA_VERSION!r}")
        )
    elif not isinstance(version, str):
        issues.append(
            Issue("version", f"change the value to the string {SCHEMA_VERSION!r}")
        )
    elif version != SCHEMA_VERSION:
        issues.append(
            Issue(
                "version",
                f"change unsupported value {version!r} to {SCHEMA_VERSION!r}",
            )
        )


def _validate_top_level_keys(config: dict, issues: list) -> None:
    for key in config:
        if key not in TOP_LEVEL_KEYS:
            issues.append(Issue(key, "remove this unknown top-level field"))


def _validate_servers(servers, issues: list) -> None:
    if servers is None:
        issues.append(
            Issue("servers", "add the required object and at least one server")
        )
        return
    if not isinstance(servers, dict):
        issues.append(
            Issue(
                "servers", "replace this value with an object mapping names to servers"
            )
        )
        return
    if not servers:
        issues.append(Issue("servers", "add at least one server definition"))
        return
    for name, server in servers.items():
        _validate_server(name, server, issues)


def _validate_server(name: str, server, issues: list) -> None:
    base = f"servers.{name}"

    if not NAME_RE.match(name):
        issues.append(Issue(base, "rename this server to match [A-Za-z0-9_.-]+"))

    if not isinstance(server, dict):
        issues.append(Issue(base, "replace this value with a JSON object"))
        return

    stype = server.get("type")
    if stype is None:
        issues.append(
            Issue(
                f"{base}.type",
                f"add this field with one of: {', '.join(SERVER_TYPES)}",
            )
        )
        return
    if stype not in SERVER_TYPES:
        issues.append(
            Issue(
                f"{base}.type",
                f"change this value to one of: {', '.join(SERVER_TYPES)}",
            )
        )
        return

    if stype == STDIO:
        _validate_stdio(base, server, issues)
    else:
        _validate_remote(base, server, issues)


def _validate_stdio(base: str, server: dict, issues: list) -> None:
    _reject_unknown_keys(base, server, STDIO_KEYS, issues)

    command = server.get("command")
    if command is None:
        issues.append(
            Issue(
                f"{base}.command", "add the executable command for this stdio server"
            )
        )
    elif not isinstance(command, str) or not command.strip():
        issues.append(
            Issue(f"{base}.command", "replace this value with a non-empty string")
        )

    args = server.get("args")
    if args is not None:
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            issues.append(
                Issue(f"{base}.args", "replace this value with a list of strings")
            )

    _validate_string_map(f"{base}.env", server.get("env"), issues)

    cwd = server.get("cwd")
    if cwd is not None and (not isinstance(cwd, str) or not cwd.strip()):
        issues.append(
            Issue(f"{base}.cwd", "replace this value with a non-empty path string")
        )


def _validate_remote(base: str, server: dict, issues: list) -> None:
    _reject_unknown_keys(base, server, REMOTE_KEYS, issues)

    url = server.get("url")
    if url is None:
        issues.append(Issue(f"{base}.url", "add the URL for this remote server"))
    elif not isinstance(url, str) or not url.strip():
        issues.append(
            Issue(f"{base}.url", "replace this value with a non-empty URL string")
        )
    elif not (url.startswith("http://") or url.startswith("https://")):
        issues.append(Issue(f"{base}.url", "add an http:// or https:// scheme"))

    _validate_string_map(f"{base}.headers", server.get("headers"), issues)


def _validate_string_map(path: str, value, issues: list) -> None:
    if value is None:
        return
    if not isinstance(value, dict):
        issues.append(
            Issue(path, "replace this value with a JSON object of string values")
        )
        return
    for key, val in value.items():
        if not isinstance(val, str):
            issues.append(Issue(f"{path}.{key}", "replace this value with a string"))


def _reject_unknown_keys(
    base: str, server: dict, allowed: frozenset, issues: list
) -> None:
    for key in server:
        if key not in allowed:
            issues.append(
                Issue(
                    f"{base}.{key}",
                    "remove this field; this server type does not use it",
                )
            )
