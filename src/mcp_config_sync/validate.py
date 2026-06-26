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
        return [Issue("$", "config root must be a JSON object")]

    issues: list = []
    _validate_version(config, issues)
    _validate_top_level_keys(config, issues)
    _validate_servers(config.get("servers"), issues)
    return issues


def _validate_version(config: dict, issues: list) -> None:
    version = config.get("version")
    if version is None:
        issues.append(Issue("version", "missing required field"))
    elif not isinstance(version, str):
        issues.append(Issue("version", "must be a string"))
    elif version != SCHEMA_VERSION:
        issues.append(
            Issue("version", f"unsupported value {version!r}, expected {SCHEMA_VERSION!r}")
        )


def _validate_top_level_keys(config: dict, issues: list) -> None:
    for key in config:
        if key not in TOP_LEVEL_KEYS:
            issues.append(Issue(key, "unknown top-level field"))


def _validate_servers(servers, issues: list) -> None:
    if servers is None:
        issues.append(Issue("servers", "missing required field"))
        return
    if not isinstance(servers, dict):
        issues.append(Issue("servers", "must be a JSON object mapping names to servers"))
        return
    if not servers:
        issues.append(Issue("servers", "must define at least one server"))
        return
    for name, server in servers.items():
        _validate_server(name, server, issues)


def _validate_server(name: str, server, issues: list) -> None:
    base = f"servers.{name}"

    if not NAME_RE.match(name):
        issues.append(Issue(base, "name must match [A-Za-z0-9_.-]+"))

    if not isinstance(server, dict):
        issues.append(Issue(base, "must be a JSON object"))
        return

    stype = server.get("type")
    if stype is None:
        issues.append(Issue(f"{base}.type", "missing required field"))
        return
    if stype not in SERVER_TYPES:
        issues.append(
            Issue(f"{base}.type", f"must be one of {', '.join(SERVER_TYPES)}")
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
        issues.append(Issue(f"{base}.command", "missing required field for a stdio server"))
    elif not isinstance(command, str) or not command.strip():
        issues.append(Issue(f"{base}.command", "must be a non-empty string"))

    args = server.get("args")
    if args is not None:
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            issues.append(Issue(f"{base}.args", "must be a list of strings"))

    _validate_string_map(f"{base}.env", server.get("env"), issues)

    cwd = server.get("cwd")
    if cwd is not None and (not isinstance(cwd, str) or not cwd.strip()):
        issues.append(Issue(f"{base}.cwd", "must be a non-empty string"))


def _validate_remote(base: str, server: dict, issues: list) -> None:
    _reject_unknown_keys(base, server, REMOTE_KEYS, issues)

    url = server.get("url")
    if url is None:
        issues.append(Issue(f"{base}.url", "missing required field for a remote server"))
    elif not isinstance(url, str) or not url.strip():
        issues.append(Issue(f"{base}.url", "must be a non-empty string"))
    elif not (url.startswith("http://") or url.startswith("https://")):
        issues.append(Issue(f"{base}.url", "must start with http:// or https://"))

    _validate_string_map(f"{base}.headers", server.get("headers"), issues)


def _validate_string_map(path: str, value, issues: list) -> None:
    if value is None:
        return
    if not isinstance(value, dict):
        issues.append(Issue(path, "must be a JSON object of string values"))
        return
    for key, val in value.items():
        if not isinstance(val, str):
            issues.append(Issue(f"{path}.{key}", "must be a string"))


def _reject_unknown_keys(base: str, server: dict, allowed: frozenset, issues: list) -> None:
    for key in server:
        if key not in allowed:
            issues.append(Issue(f"{base}.{key}", "unknown field for this server type"))
