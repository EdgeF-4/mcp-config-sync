"""Converter for VS Code.

VS Code reads ``.vscode/mcp.json`` and expects a top-level ``servers`` object.
Unlike Claude Desktop, every entry names its transport with an explicit ``type``
field: ``stdio`` for a local process, ``http`` or ``sse`` for a remote endpoint.
That makes VS Code the structurally different target, which is exactly why it is
in this first pass.
"""

from __future__ import annotations

from ..schema import HTTP, STDIO
from ._helpers import remote_from, stdio_from_entry
from .base import ConversionResult, Converter, ImportResult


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

    def to_canonical(self, client_config: dict) -> ImportResult:
        servers = {}
        warnings: list = []

        for name, entry in client_config.get("servers", {}).items():
            if not isinstance(entry, dict):
                warnings.append(
                    f"{name}: entry is not an object; skipped. "
                    "Replace it with an object containing 'command' or 'url', then retry"
                )
                continue
            stype = entry.get("type")
            if stype == STDIO or (stype is None and "command" in entry):
                servers[name] = stdio_from_entry(entry)
            elif stype in (HTTP, "sse") or "url" in entry:
                server_type = stype if stype in (HTTP, "sse") else HTTP
                if stype not in (HTTP, "sse"):
                    warnings.append(
                        f"{name}: remote transport not stated by the source; "
                        f"assumed '{HTTP}'. Set type to 'http' or 'sse' in the "
                        "canonical output before deploying"
                    )
                servers[name] = remote_from(
                    entry.get("url"), server_type, entry.get("headers")
                )
            else:
                warnings.append(
                    f"{name}: entry has neither 'command' nor 'url'; skipped. "
                    "Add one of those fields to the source entry, then retry"
                )

        if "inputs" in client_config:
            warnings.append(
                "VS Code 'inputs' (prompted variables) are not imported; "
                "set the resolved values in the canonical config before deploying"
            )

        return self._wrap(servers, warnings)

    def default_path_hint(self) -> str:
        return "Workspace: .vscode/mcp.json"
