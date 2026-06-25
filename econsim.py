"""Run EconSimulator directly from a source checkout.

This avoids requiring packaging tools in the virtual environment.
"""

from __future__ import annotations

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from econsimulator.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
