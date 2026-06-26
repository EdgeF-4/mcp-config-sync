"""Shared contract for client converters.

A converter takes a validated canonical document and returns the config in the
shape one client expects, plus a list of human-readable warnings for anything
that did not map cleanly (a field the client ignores, a server it cannot run).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ConversionResult:
    """The generated client config and any warnings raised while building it."""

    config: dict
    warnings: list = field(default_factory=list)


class Converter:
    """Base class. Each client subclasses this and implements ``convert``.

    Subclasses set ``client_id`` (used on the command line), ``display_name``
    (shown to people) and ``output_filename`` (the file ``sync`` writes).
    """

    client_id = ""
    display_name = ""
    output_filename = ""

    def convert(self, canonical: dict) -> ConversionResult:
        raise NotImplementedError

    def default_path_hint(self) -> str:
        """Where this client usually expects its config. Informational only."""

        return ""
