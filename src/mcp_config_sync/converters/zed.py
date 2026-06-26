"""Converter for Zed.

Zed keeps MCP (context) servers in its ``settings.json`` under a top-level
``context_servers`` object. A manually added server is marked ``"source":
"custom"`` and otherwise looks like a local process: ``command``, ``args`` and
``env``. Zed runs these as local processes, so remote (http or sse) servers are
skipped with a warning, and there is no working directory field, so ``cwd`` is
dropped with a warning.

On import this also understands Zed's older shape, where the command was nested
as ``{"command": {"path": ..., "args": ..., "env": ...}}``.
"""

from __future__ import annotations

from ..schema import STDIO
from ._helpers import stdio_from_entry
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
                warnings.append(
                    f"{name}: Zed runs local context servers only; "
                    f"remote '{server.get('type')}' server skipped"
                )
                continue

            entry = {"source": "custom", "command": server["command"]}
            if server.get("args"):
                entry["args"] = list(server["args"])
            if server.get("env"):
                entry["env"] = dict(server["env"])
            if server.get("cwd"):
                warnings.append(f"{name}: Zed ignores 'cwd'; field dropped")
            servers[name] = entry

        return ConversionResult({"context_servers": servers}, warnings)

    def to_canonical(self, client_config: dict) -> ImportResult:
        servers = {}
        warnings: list = []

        for name, entry in client_config.get("context_servers", {}).items():
            if not isinstance(entry, dict):
                warnings.append(f"{name}: entry is not an object; skipped")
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
            else:
                warnings.append(f"{name}: entry has no 'command'; skipped")

        return self._wrap(servers, warnings)

    def default_path_hint(self) -> str:
        return "~/.config/zed/settings.json (key: context_servers)"
