"""Load the canonical config from disk and guard the secret file.

The canonical document can hold tokens inside ``env`` and ``headers``, so the
real file (``config.json``) is gitignored and meant to be ``chmod 600``. The
loader warns if that file is readable by anyone else.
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
        raise ConfigError(
            f"file not found: {path}. Check the path or create the file, then retry"
        ) from exc
    except IsADirectoryError as exc:
        raise ConfigError(
            f"expected a JSON file but found a directory: {path}. "
            "Choose a JSON file path, then retry"
        ) from exc
    except PermissionError as exc:
        raise ConfigError(
            f"cannot read {path}: permission denied. "
            "Grant read access or choose a readable file, then retry"
        ) from exc
    except UnicodeDecodeError as exc:
        raise ConfigError(
            f"file is not UTF-8 text: {path}. Convert it to UTF-8 JSON, then retry"
        ) from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"file is not valid JSON ({path}): {exc}. "
            f"Fix the JSON near line {exc.lineno}, column {exc.colno}, then retry"
        ) from exc
    except OSError as exc:
        reason = exc.strerror or str(exc)
        raise ConfigError(
            f"cannot read {path}: {reason}. Check the path and file access, then retry"
        ) from exc


def permission_warnings(path: str) -> list:
    """Return warnings if the secret file is exposed to group or other users.

    This is a POSIX-only check. On other platforms it returns no warnings, since
    the mode bits do not carry the same meaning.
    """

    if os.name != "posix":
        return []

    try:
        mode = os.stat(path).st_mode
    except OSError as exc:
        reason = exc.strerror or str(exc)
        return [
            f"could not check permissions for {path}: {reason}; "
            "check the path, then retry"
        ]
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        return [
            f"{path} is readable by group or other users; "
            f"run 'chmod 600 {path}' to keep your tokens private"
        ]
    return []
