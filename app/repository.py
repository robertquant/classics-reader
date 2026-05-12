from __future__ import annotations

from app.db import get_conn
from app.models import BookInput

try:
    import jieba
except ImportError:
    jieba = None


def tokenize(text: str) -> str:
    if jieba is None:
        return " ".join(text)
    return " ".join(token for token in jieba.cut(text) if token.strip())


def import_book(book: BookInput, replace: bool = False) -> int:
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM books WHERE title = ? AND source = ?",
            (book.title, book.source),
        ).fetchone()
        if existing and replace:
            conn.execute("DELETE FROM books WHERE id = ?", (existing["id"],))
        elif existing:
            return int(existing["id"])

        cursor = conn.execute(
            """
            INSERT INTO books(title, author, dynasty, category, source, description)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (book.title, book.author, book.dynasty, book.category, book.source, book.description),
        )
        book_id = int(cursor.lastrowid)

        for order, chapter in enumerate(book.chapters, start=1):
            source_text = f"{chapter.title}\n{chapter.author}\n{chapter.content}"
            tokens = tokenize(source_text)
            cursor = conn.execute(
                """
                INSERT INTO chapters(book_id, title, author, dynasty, chapter_order, content, tokens)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    book_id,
                    chapter.title,
                    chapter.author,
                    chapter.dynasty or book.dynasty,
                    order,
                    chapter.content,
                    tokens,
                ),
            )
            chapter_id = int(cursor.lastrowid)
            conn.execute(
                """
                INSERT INTO chapter_fts(rowid, title, author, content, tokens)
                VALUES (?, ?, ?, ?, ?)
                """,
                (chapter_id, chapter.title, chapter.author, chapter.content, tokens),
            )

        return book_id
