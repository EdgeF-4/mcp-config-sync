"""Shared contract for client converters.

A converter works in two directions. ``convert`` takes a validated canonical
document and returns the config in the shape one client expects (export).
``to_canonical`` reads a client's own config file back into the canonical shape
(import). Both directions return human-readable warnings for anything that did
not map cleanly: a field the client ignores, a server it cannot run, or a
transport the source file did not name.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..schema import SCHEMA_VERSION


@dataclass
class ConversionResult:
    """The generated client config and any warnings raised while building it."""

    config: dict
    warnings: list = field(default_factory=list)


@dataclass
class ImportResult:
    """A canonical document parsed from a client file, plus any warnings."""

    canonical: dict
    warnings: list = field(default_factory=list)


class Converter:
    """Base class. Each client subclasses this and implements ``convert``.

    Subclasses set ``client_id`` (used on the command line), ``display_name``
    (shown to people) and ``output_filename`` (the file ``sync`` writes). A
    converter that can read its client's file back into the canonical shape also
    implements ``to_canonical`` and leaves ``supports_import`` true.
    """

    client_id = ""
    display_name = ""
    output_filename = ""
    supports_import = True

    def convert(self, canonical: dict) -> ConversionResult:
        raise NotImplementedError

    def to_canonical(self, client_config: dict) -> ImportResult:
        raise NotImplementedError

    def default_path_hint(self) -> str:
        """Where this client usually expects its config. Informational only."""

        return ""

    @staticmethod
    def _wrap(servers: dict, warnings: list) -> ImportResult:
        """Wrap a servers map in a full canonical document for import results."""

        return ImportResult({"version": SCHEMA_VERSION, "servers": servers}, warnings)
