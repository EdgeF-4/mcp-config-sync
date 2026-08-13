"""Converter for Cursor.

Cursor reads ``mcp.json`` (per project at ``.cursor/mcp.json`` or globally at
``~/.cursor/mcp.json``) and expects a top-level ``mcpServers`` object. A local
server carries ``command``, ``args`` and ``env``. A remote server carries a
``url`` and optional ``headers``; Cursor selects the transport from the endpoint
itself, so the canonical ``http`` and ``sse`` distinction is not written out.
There is no working directory field, so ``cwd`` is dropped with a warning.
"""

from __future__ import annotations

from ..schema import STDIO
from ._helpers import server_from_mcp_entry
from .base import ConversionResult, Converter, ImportResult


class CursorConverter(Converter):
    client_id = "cursor"
    display_name = "Cursor"
    output_filename = "mcp.json"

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
                        f"{name}: Cursor ignores 'cwd'; field dropped. "
                        "Run the command from its required directory or choose a target that keeps cwd"
                    )
            else:
                entry = {"url": server["url"]}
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
        return "Project: .cursor/mcp.json, Global: ~/.cursor/mcp.json"
