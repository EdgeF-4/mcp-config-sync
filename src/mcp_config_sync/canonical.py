"""Load the canonical config from disk and guard the secret file.

The canonical document doubles as the place I keep tokens (inside ``env`` and
``headers``), so the real file (``config.json``) is gitignored and meant to be
``chmod 600``. The loader warns if that file is readable by anyone else.
"""

from __future__ import annotations

import json
import os
import stat


class ConfigError(Exception):
    """Raised when the canonical file cannot be read or parsed."""


def load_canonical(path: str) -> dict:
    """Read and JSON-decode the canonical config at ``path``."""

    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError as exc:
        raise ConfigError(f"config file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"config file is not valid JSON ({path}): {exc}") from exc


def permission_warnings(path: str) -> list:
    """Return warnings if the secret file is exposed to group or other users.

    This is a POSIX-only check. On other platforms it returns no warnings, since
    the mode bits do not carry the same meaning.
    """

    if os.name != "posix":
        return []

    mode = os.stat(path).st_mode
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        return [
            f"{path} is readable by group or other users; "
            f"run 'chmod 600 {path}' to keep your tokens private"
        ]
    return []
