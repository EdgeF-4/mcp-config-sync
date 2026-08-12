"""Generic ``mcpServers`` target.

``mcpServers`` is the shape most MCP clients converged on, so this target writes
a neutral version of it that keeps every field, including the transport ``type``
and the working directory. Because nothing is dropped, the generic file is the
safest interchange format: it round-trips through this tool without loss and is
a sensible thing to hand to a client this tool does not model yet.
"""

from __future__ import annotations

from ..schema import STDIO
from ._helpers import server_from_mcp_entry
from .base import ConversionResult, Converter, ImportResult


class GenericConverter(Converter):
    client_id = "generic"
    display_name = "Generic JSON (mcpServers)"
    output_filename = "mcpServers.json"

    def convert(self, canonical: dict) -> ConversionResult:
        servers = {}

        for name, server in canonical.get("servers", {}).items():
            if server.get("type") == STDIO:
                entry = {"type": STDIO, "command": server["command"]}
                if server.get("args"):
                    entry["args"] = list(server["args"])
                if server.get("env"):
                    entry["env"] = dict(server["env"])
                if server.get("cwd"):
                    entry["cwd"] = server["cwd"]
            else:
                entry = {"type": server["type"], "url": server["url"]}
                if server.get("headers"):
                    entry["headers"] = dict(server["headers"])
            servers[name] = entry

        return ConversionResult({"mcpServers": servers}, [])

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
        return "A neutral mcpServers file accepted by many MCP clients"
