"""Operations that combine the converters into one step.

``transfer`` reads one client's file, runs it through the canonical shape, and
emits another client's file, so a setup can move straight from one tool to
another. ``merge`` combines several canonical documents into one, with a policy
for what to do when two of them name the same server.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .registry import get_converter
from .schema import SCHEMA_VERSION
from .validate import validate_canonical


class TransferError(Exception):
    """Raised when a source file does not produce a valid canonical config."""

    def __init__(self, issues: list):
        self.issues = issues
        super().__init__(
            "the source file does not produce a valid canonical config; "
            "fix the reported source entries, then retry"
        )


class MergeConflictError(Exception):
    """Raised when sources define the same server name and the policy is error."""

    def __init__(self, conflicts: list):
        self.conflicts = conflicts
        names = ", ".join(conflicts)
        super().__init__(
            f"server names defined by more than one source: {names}; "
            "choose the first or last conflict policy, then retry"
        )


@dataclass
class TransferResult:
    """The generated target config and every warning raised along the way."""

    config: dict
    warnings: list = field(default_factory=list)


@dataclass
class MergeResult:
    """The combined canonical document and any warnings raised while merging."""

    canonical: dict
    warnings: list = field(default_factory=list)


def transfer(source_id: str, target_id: str, client_config: dict) -> TransferResult:
    """Import ``client_config`` from ``source_id`` and emit it for ``target_id``.

    Warnings from both halves are kept together. If the source file does not
    produce a valid canonical document, this raises :class:`TransferError` rather
    than emit a broken target file.
    """

    importer = get_converter(source_id)
    exporter = get_converter(target_id)

    try:
        imported = importer.to_canonical(client_config)
    except (AttributeError, TypeError) as exc:
        raise TransferError(
            ["$: replace the source server map with a JSON object, then retry"]
        ) from exc
    issues = validate_canonical(imported.canonical)
    if issues:
        raise TransferError(issues)

    exported = exporter.convert(imported.canonical)
    return TransferResult(exported.config, list(imported.warnings) + exported.warnings)


def merge(configs: list, on_conflict: str = "error") -> MergeResult:
    """Combine the ``servers`` of several canonical documents into one.

    ``on_conflict`` decides what happens when two sources define the same server
    name: ``"error"`` collects every clash and raises :class:`MergeConflictError`,
    ``"first"`` keeps the earliest definition, and ``"last"`` keeps the latest.
    Sources are merged in the order given.
    """

    merged: dict = {}
    warnings: list = []
    conflicts: list = []

    for config in configs:
        for name, server in config.get("servers", {}).items():
            if name in merged:
                if name not in conflicts:
                    conflicts.append(name)
                if on_conflict == "last":
                    warnings.append(
                        f"{name}: defined by more than one source; kept the last. "
                        "Review the selected definition before deploying"
                    )
                    merged[name] = server
                elif on_conflict == "first":
                    warnings.append(
                        f"{name}: defined by more than one source; kept the first. "
                        "Review the selected definition before deploying"
                    )
                # "error" leaves the earlier value in place and raises below.
            else:
                merged[name] = server

    if on_conflict == "error" and conflicts:
        raise MergeConflictError(conflicts)

    return MergeResult({"version": SCHEMA_VERSION, "servers": merged}, warnings)
