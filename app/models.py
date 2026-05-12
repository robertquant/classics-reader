from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ChapterInput:
    title: str
    content: str
    author: str = ""
    dynasty: str = ""


@dataclass
class BookInput:
    title: str
    author: str = ""
    dynasty: str = ""
    category: str = ""
    source: str = ""
    description: str = ""
    chapters: list[ChapterInput] = field(default_factory=list)
