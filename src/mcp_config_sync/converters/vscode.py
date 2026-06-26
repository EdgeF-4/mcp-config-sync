"""Converter for VS Code.

VS Code reads ``.vscode/mcp.json`` and expects a top-level ``servers`` object.
Unlike Claude Desktop, every entry names its transport with an explicit ``type``
field: ``stdio`` for a local process, ``http`` or ``sse`` for a remote endpoint.
That makes VS Code the structurally different target, which is exactly why it is
in this first pass.
"""

from __future__ import annotations

from ..schema import STDIO
from .base import ConversionResult, Converter


class VSCodeConverter(Converter):
    client_id = "vscode"
    display_name = "VS Code"
    output_filename = "mcp.json"

    def convert(self, canonical: dict) -> ConversionResult:
        servers = {}
        warnings: list = []

        for name, server in canonical.get("servers", {}).items():
            stype = server.get("type")
            if stype == STDIO:
                entry = {"type": STDIO, "command": server["command"]}
                if server.get("args"):
                    entry["args"] = list(server["args"])
                if server.get("env"):
                    entry["env"] = dict(server["env"])
                if server.get("cwd"):
                    entry["cwd"] = server["cwd"]
            else:
                entry = {"type": stype, "url": server["url"]}
                if server.get("headers"):
                    entry["headers"] = dict(server["headers"])
            servers[name] = entry

        return ConversionResult({"servers": servers}, warnings)

    def default_path_hint(self) -> str:
        return "Workspace: .vscode/mcp.json"
