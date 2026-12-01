"""Replay of a recorded case with no key and no network: ``python -m demo.replay``.

The same as ``precedent replay [--case backstage|keys|statements]``. The fixtures are in
``demo/replay_cases``; the code that runs on them is ``precedent/replay.py``.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from precedent.replay import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
