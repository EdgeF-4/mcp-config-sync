"""Converter for Claude Desktop.

Claude Desktop reads ``claude_desktop_config.json`` and expects a top-level
``mcpServers`` object. Each entry is a local process described by ``command``,
``args`` and ``env``. There is no ``type`` field and the local config format
does not run remote (http or sse) servers, so those are skipped with a warning.
"""

from __future__ import annotations

from ..schema import STDIO
from ._helpers import server_from_mcp_entry
from .base import ConversionResult, Converter, ImportResult


class ClaudeDesktopConverter(Converter):
    client_id = "claude-desktop"
    display_name = "Claude Desktop"
    output_filename = "claude_desktop_config.json"

    def convert(self, canonical: dict) -> ConversionResult:
        servers = {}
        warnings: list = []

        for name, server in canonical.get("servers", {}).items():
            if server.get("type") != STDIO:
                warnings.append(
                    f"{name}: Claude Desktop's config runs local servers only; "
                    f"remote '{server.get('type')}' server skipped. "
                    "Choose a remote-capable target or remove this server, then retry"
                )
                continue

            entry = {"command": server["command"]}
            if server.get("args"):
                entry["args"] = list(server["args"])
            if server.get("env"):
                entry["env"] = dict(server["env"])
            if server.get("cwd"):
                warnings.append(
                    f"{name}: Claude Desktop ignores 'cwd'; field dropped. "
                    "Run the command from its required directory or choose a target that keeps cwd"
                )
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
        return (
            "macOS: ~/Library/Application Support/Claude/claude_desktop_config.json, "
            "Windows: %APPDATA%\\Claude\\claude_desktop_config.json"
        )
