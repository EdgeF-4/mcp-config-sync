"""Converter for Windsurf (Cascade).

Windsurf reads ``~/.codeium/windsurf/mcp_config.json`` and expects a top-level
``mcpServers`` object. A local server carries ``command``, ``args`` and ``env``.
The one structural difference from the other ``mcpServers`` clients is the
remote field: Windsurf names a remote endpoint ``serverUrl`` rather than ``url``.
There is no working directory field, so ``cwd`` is dropped with a warning.
"""

from __future__ import annotations

from ..schema import STDIO
from ._helpers import server_from_mcp_entry
from .base import ConversionResult, Converter, ImportResult


class WindsurfConverter(Converter):
    client_id = "windsurf"
    display_name = "Windsurf"
    output_filename = "mcp_config.json"

    def convert(self, canonical: dict) -> ConversionResult:
        servers = {}
        warnings: list = []

        for name, server in canonical.get("servers", {}).items():
            if server.get("type") == STDIO:
                entry = {"command": server["command"]}
                if server.get("args"):
                    entry["args"] = list(server["args"])
                if server.get("env"):
                    entry["env"] = dict(server["env"])
                if server.get("cwd"):
                    warnings.append(
                        f"{name}: Windsurf ignores 'cwd'; field dropped. "
                        "Run the command from its required directory or choose a target that keeps cwd"
                    )
            else:
                entry = {"serverUrl": server["url"]}
                if server.get("headers"):
                    entry["headers"] = dict(server["headers"])
            servers[name] = entry

        return ConversionResult({"mcpServers": servers}, warnings)

    def to_canonical(self, client_config: dict) -> ImportResult:
        servers = {}
        warnings: list = []

        for name, entry in client_config.get("mcpServers", {}).items():
            server, entry_warnings = server_from_mcp_entry(name, entry)
            warnings.extend(entry_warnings)
            if server is not None:
                servers[name] = server

        return self._wrap(servers, warnings)

    def default_path_hint(self) -> str:
        return "~/.codeium/windsurf/mcp_config.json"
