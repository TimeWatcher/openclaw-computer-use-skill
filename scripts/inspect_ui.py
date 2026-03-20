from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from computer_use import SelectorSpec
from computer_use.windows import WindowManager


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Dump a window's UI Automation tree.")
    parser.add_argument("--title", default=None, help="Window title substring.")
    parser.add_argument("--title-regex", default=None, help="Window title regex.")
    parser.add_argument("--backend", default="uia", choices=["uia", "win32"])
    parser.add_argument("--depth", type=int, default=4)
    parser.add_argument("--children", type=int, default=50)
    parser.add_argument("--active", action="store_true", help="Inspect the active window.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    manager = WindowManager()
    selector = SelectorSpec(
        backend=args.backend,
        window_title=args.title,
        window_title_regex=args.title_regex,
        prefer_active_window=args.active or (not args.title and not args.title_regex),
    )
    for line in manager.dump_tree(selector=selector, max_depth=args.depth, max_children=args.children):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
