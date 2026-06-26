"""mcp-config-sync: one canonical MCP config in, every client config out."""

from __future__ import annotations

from .canonical import ConfigError, load_canonical, permission_warnings
from .converters.base import ConversionResult, ImportResult
from .operations import (
    MergeConflictError,
    MergeResult,
    TransferError,
    TransferResult,
    merge,
    transfer,
)
from .registry import UnknownClientError, available_clients, get_converter
from .validate import Issue, validate_canonical

__version__ = "0.1.0"

__all__ = [
    "ConfigError",
    "ConversionResult",
    "ImportResult",
    "Issue",
    "MergeConflictError",
    "MergeResult",
    "TransferError",
    "TransferResult",
    "UnknownClientError",
    "available_clients",
    "get_converter",
    "load_canonical",
    "merge",
    "permission_warnings",
    "transfer",
    "validate_canonical",
    "__version__",
]
