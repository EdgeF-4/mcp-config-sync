"""Registry of available client converters.

New clients register here. Everything else (the CLI, ``sync``) discovers targets
through this one place, so adding a client never means editing the command line.
"""

from __future__ import annotations

from .converters.base import Converter
from .converters.claude_desktop import ClaudeDesktopConverter
from .converters.cursor import CursorConverter
from .converters.generic import GenericConverter
from .converters.vscode import VSCodeConverter
from .converters.windsurf import WindsurfConverter
from .converters.zed import ZedConverter


class UnknownClientError(Exception):
    """Raised when a client id is asked for that is not registered."""


_CONVERTERS = {
    converter.client_id: converter
    for converter in (
        ClaudeDesktopConverter(),
        CursorConverter(),
        GenericConverter(),
        VSCodeConverter(),
        WindsurfConverter(),
        ZedConverter(),
    )
}


def available_clients() -> list:
    """Return the registered client ids, sorted."""

    return sorted(_CONVERTERS)


def get_converter(client_id: str) -> Converter:
    """Return the converter for ``client_id`` or raise :class:`UnknownClientError`."""

    try:
        return _CONVERTERS[client_id]
    except KeyError:
        known = ", ".join(available_clients())
        raise UnknownClientError(
            f"unknown client {client_id!r}; choose one of: {known}. "
            "Run 'mcp-config-sync list-clients' for path details, then retry"
        ) from None
