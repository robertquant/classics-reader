from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from app.models import BookInput, ChapterInput
from app.repository import import_book


SUPPORTED_PATTERNS = [
    ("论语", "先秦", "经部", "论语/lunyu.json"),
    ("诗经", "先秦", "经部", "诗经/shijing.json"),
    ("四书五经", "", "经部", "四书五经/*.json"),
    ("蒙学", "", "子部", "蒙学/*.json"),
    ("楚辞", "战国", "集部", "楚辞/*.json"),
    ("曹操诗集", "东汉", "集部", "曹操诗集/*.json"),
    ("纳兰性德诗集", "清", "集部", "纳兰性德/*.json"),
    ("唐诗三百首", "唐", "集部", "全唐诗/唐诗三百首.json"),
    ("全唐诗", "唐", "集部", "全唐诗/poet.tang.*.json"),
    ("全宋诗", "宋", "集部", "全唐诗/poet.song.*.json"),
    ("宋词", "宋", "集部", "宋词/ci.song.*.json"),
    ("元曲", "元", "集部", "元曲/*.json"),
]


def import_chinese_poetry(root: Path, limit: int | None = None, replace: bool = False) -> dict[str, int]:
    root = root.resolve()
    if not root.exists():
        raise FileNotFoundError(f"chinese-poetry path not found: {root}")

    summary: dict[str, int] = {}
    remaining = limit

    for book_title, dynasty, category, pattern in SUPPORTED_PATTERNS:
        chapters: list[ChapterInput] = []
        for file_path in sorted(root.glob(pattern)):
            for chapter in parse_json_file(file_path, default_dynasty=dynasty):
                chapters.append(chapter)
                if remaining is not None:
                    remaining -= 1
                    if remaining <= 0:
                        break
            if remaining is not None and remaining <= 0:
                break

        if chapters:
            book = BookInput(
                title=book_title,
                dynasty=dynasty,
                category=category,
                source=f"chinese-poetry:{pattern}",
                description="导入自 chinese-poetry/chinese-poetry。",
                chapters=chapters,
            )
            import_book(book, replace=replace)
            summary[book_title] = len(chapters)

        if remaining is not None and remaining <= 0:
            break

    return summary


def parse_json_file(file_path: Path, default_dynasty: str = "") -> Iterable[ChapterInput]:
    data = json.loads(file_path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("chapters") or data.get("paragraphs") or [data]
    if not isinstance(data, list):
        return []

    return [chapter for item in data if (chapter := parse_item(item, default_dynasty))]


def parse_item(item: object, default_dynasty: str = "") -> ChapterInput | None:
    if isinstance(item, str):
        text = item.strip()
        return ChapterInput(title=text[:24] or "正文", content=text, dynasty=default_dynasty) if text else None
    if not isinstance(item, dict):
        return None

    title = first_text(item, "title", "chapter", "rhythmic", "section", "name") or "无题"
    author = first_text(item, "author", "poet") or ""
    dynasty = first_text(item, "dynasty") or default_dynasty
    paragraphs = first_list(item, "paragraphs", "paragraph", "content", "strains", "text")
    notes = first_list(item, "notes", "comment", "comments")

    content_parts: list[str] = []
    if paragraphs:
        content_parts.extend(str(part).strip() for part in paragraphs if str(part).strip())
    else:
        for value_key in ("content", "text"):
            value = item.get(value_key)
            if isinstance(value, str) and value.strip():
                content_parts.append(value.strip())

    if notes:
        clean_notes = [str(note).strip() for note in notes if str(note).strip()]
        if clean_notes:
            content_parts.append("注：" + "\n".join(clean_notes))

    content = "\n".join(content_parts).strip()
    if not content:
        return None

    display_title = title
    if author and author not in display_title:
        display_title = f"{title} / {author}"

    return ChapterInput(title=display_title, author=author, dynasty=dynasty, content=content)


def first_text(item: dict, *keys: str) -> str:
    for key in keys:
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def first_list(item: dict, *keys: str) -> list:
    for key in keys:
        value = item.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, str) and value.strip():
            return [value]
    return []
