"""Canonical MCP config schema.

One canonical document describes a set of MCP servers. Each supported client
(Claude Desktop, VS Code, and others) then gets generated from it. This module
holds the shape of that canonical document in one place so the validator and the
converters never drift apart.

Canonical shape::

    {
      "version": "1",
      "servers": {
        "<name>": {
          "type": "stdio" | "http" | "sse",
          ...type-specific fields...
        }
      }
    }

A local (stdio) server carries ``command`` plus optional ``args``, ``env`` and
``cwd``. A remote server (``http`` or ``sse``) carries ``url`` plus optional
``headers``.
"""

from __future__ import annotations

import re

# Bump this when the canonical shape changes in a way old files cannot satisfy.
SCHEMA_VERSION = "1"

# Server transport types the canonical document understands.
STDIO = "stdio"
HTTP = "http"
SSE = "sse"
SERVER_TYPES = (STDIO, HTTP, SSE)
REMOTE_TYPES = (HTTP, SSE)

# Server names map onto file keys and CLI arguments, so keep them tame.
NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")

# Allowed top-level keys in the canonical document.
TOP_LEVEL_KEYS = frozenset({"version", "servers"})

# Allowed keys per server type. ``type`` is common to all of them.
_COMMON_KEYS = frozenset({"type"})
STDIO_KEYS = _COMMON_KEYS | frozenset({"command", "args", "env", "cwd"})
REMOTE_KEYS = _COMMON_KEYS | frozenset({"url", "headers"})
