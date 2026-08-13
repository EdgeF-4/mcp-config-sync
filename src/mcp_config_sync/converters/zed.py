"""Converter for Zed.

Zed keeps MCP (context) servers in its ``settings.json`` under a top-level
``context_servers`` object. A local server carries ``command``, ``args`` and
``env``. A remote server carries ``url`` and optional ``headers``. There is no
working directory field, so ``cwd`` is dropped with a warning.

On import this also understands Zed's older shape, where the command was nested
as ``{"command": {"path": ..., "args": ..., "env": ...}}``.
"""

from __future__ import annotations

from ..schema import HTTP, STDIO
from ._helpers import remote_from, stdio_from_entry
from .base import ConversionResult, Converter, ImportResult


class ZedConverter(Converter):
    client_id = "zed"
    display_name = "Zed"
    output_filename = "settings.json"

    def convert(self, canonical: dict) -> ConversionResult:
        servers = {}
        warnings: list = []

        for name, server in canonical.get("servers", {}).items():
            if server.get("type") != STDIO:
                entry = {"url": server["url"]}
                if server.get("headers"):
                    entry["headers"] = dict(server["headers"])
                servers[name] = entry
                continue

            entry = {"command": server["command"]}
            if server.get("args"):
                entry["args"] = list(server["args"])
            if server.get("env"):
                entry["env"] = dict(server["env"])
            if server.get("cwd"):
                warnings.append(
                    f"{name}: Zed ignores 'cwd'; field dropped. "
                    "Run the command from its required directory or choose a target that keeps cwd"
                )
            servers[name] = entry

        return ConversionResult({"context_servers": servers}, warnings)

    def to_canonical(self, client_config: dict) -> ImportResult:
        servers = {}
        warnings: list = []

        for name, entry in client_config.get("context_servers", {}).items():
            if not isinstance(entry, dict):
                warnings.append(
                    f"{name}: entry is not an object; skipped. "
                    "Replace it with an object containing 'command' or 'url', then retry"
                )
                continue

            command = entry.get("command")
            if isinstance(command, dict):
                # Older Zed shape: command is a nested {path, args, env} object.
                servers[name] = stdio_from_entry(
                    {
                        "command": command.get("path"),
                        "args": command.get("args"),
                        "env": command.get("env"),
                    }
                )
            elif isinstance(command, str):
                servers[name] = stdio_from_entry(entry)
            elif entry.get("url"):
                servers[name] = remote_from(entry["url"], HTTP, entry.get("headers"))
                warnings.append(
                    f"{name}: remote transport not stated by the source; "
                    f"assumed '{HTTP}'. Set type to 'http' or 'sse' in the "
                    "canonical output before deploying"
                )
            else:
                warnings.append(
                    f"{name}: entry has neither 'command' nor 'url'; skipped. "
                    "Add one of those fields to the source entry, then retry"
                )

        return self._wrap(servers, warnings)

    def default_path_hint(self) -> str:
        return "~/.config/zed/settings.json (key: context_servers)"
