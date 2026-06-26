"""Make the package importable from a fresh clone without installing first.

This puts ``src`` on the path so ``pytest`` works right after cloning. For real
use, install with ``pip install -e .`` and the console script is available too.
"""

import os
import sys

import pytest

_SRC = os.path.join(os.path.dirname(__file__), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)


@pytest.fixture
def repo_root() -> str:
    return os.path.dirname(__file__)
