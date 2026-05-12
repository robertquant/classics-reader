from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import init_db
from app.importers.chinese_poetry import import_chinese_poetry


def main() -> None:
    parser = argparse.ArgumentParser(description="Import chinese-poetry JSON data.")
    parser.add_argument("source", type=Path, help="Path to chinese-poetry repository")
    parser.add_argument("--limit", type=int, default=1000, help="Max chapters to import. Use 0 for no limit.")
    parser.add_argument("--replace", action="store_true", help="Replace existing imported books.")
    args = parser.parse_args()

    init_db()
    summary = import_chinese_poetry(args.source, limit=args.limit or None, replace=args.replace)
    total = sum(summary.values())
    for title, count in summary.items():
        print(f"{title}: {count}")
    print(f"Imported chapters: {total}")


if __name__ == "__main__":
    main()
