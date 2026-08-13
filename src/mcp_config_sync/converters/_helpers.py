"""Shared helpers for parsing client configs back into canonical servers.

The export side of each converter is bespoke, but the import side overlaps a
lot: several clients (Claude Desktop, Cursor, Windsurf, and the generic target)
keep their servers under an ``mcpServers`` map whose entries look almost the
same. Rather than repeat the same inference in each module, the import path
funnels those entries through here. The canonical server shape is defined in
schema.py; this module is the single writer of that shape on the import path.
"""

from __future__ import annotations

from ..schema import HTTP, STDIO


def _present(value) -> bool:
    """True when a value is worth carrying into the canonical document."""

    return value is not None and value != "" and value != [] and value != {}


def stdio_from_entry(entry: dict) -> dict:
    """Build a canonical stdio server from a client entry.

    Values are passed through as found; anything malformed (for example ``args``
    that is not a list of strings) is left for the validator to report against
    the produced canonical document rather than guessed at here.
    """

    server = {"type": STDIO}
    if "command" in entry:
        server["command"] = entry["command"]
    if _present(entry.get("args")):
        server["args"] = entry["args"]
    if _present(entry.get("env")):
        server["env"] = entry["env"]
    if _present(entry.get("cwd")):
        server["cwd"] = entry["cwd"]
    return server


def remote_from(url, server_type: str, headers) -> dict:
    """Build a canonical remote (http/sse) server."""

    server = {"type": server_type, "url": url}
    if _present(headers):
        server["headers"] = headers
    return server


def server_from_mcp_entry(name: str, entry):
    """Infer one canonical server from an ``mcpServers``-style entry.

    Returns ``(server, warnings)``. ``server`` is ``None`` when the entry cannot
    be understood. Local entries carry ``command``; remote ones carry ``url``
    (Cursor, Claude Desktop) or ``serverUrl`` (Windsurf). When a remote entry
    does not name its transport, ``http`` is assumed and a warning is raised.
    """

    if not isinstance(entry, dict):
        return None, [
            f"{name}: entry is not an object; skipped. "
            "Replace it with an object containing 'command' or a server URL, then retry"
        ]

    if "command" in entry:
        return stdio_from_entry(entry), []

    url = entry.get("url") or entry.get("serverUrl")
    if url:
        declared = entry.get("type")
        server_type = declared if declared in (HTTP, "sse") else HTTP
        warnings = []
        if declared not in (HTTP, "sse"):
            warnings.append(
                f"{name}: remote transport not stated by the source; assumed '{HTTP}'. "
                "Set type to 'http' or 'sse' in the canonical output before deploying"
            )
        return remote_from(url, server_type, entry.get("headers")), warnings

    return None, [
        f"{name}: entry has neither 'command' nor a server URL; skipped. "
        "Add one of those fields to the source entry, then retry"
    ]
