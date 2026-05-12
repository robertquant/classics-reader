import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import init_db
from app.models import BookInput, ChapterInput
from app.repository import import_book


def main() -> None:
    init_db()
    import_book(
        BookInput(
            title="原型样例",
            dynasty="先秦",
            category="经部",
            source="sample",
            description="用于首次启动验证的内置样例。",
            chapters=[
                ChapterInput(title="学而", author="孔子弟子及再传弟子", content="子曰：学而时习之，不亦说乎？有朋自远方来，不亦乐乎？人不知而不愠，不亦君子乎？"),
                ChapterInput(title="为政", author="孔子弟子及再传弟子", content="子曰：为政以德，譬如北辰，居其所而众星共之。"),
            ],
        )
    )
    print("Sample data imported.")


if __name__ == "__main__":
    main()
