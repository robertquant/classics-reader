from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.db import BASE_DIR, get_conn, init_db
from app.importers.chinese_poetry import import_chinese_poetry

app = FastAPI(title="本地古籍阅读与检索库")
templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/")
def home(request: Request):
    with get_conn() as conn:
        stats = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM books) AS book_count,
                (SELECT COUNT(*) FROM chapters) AS chapter_count,
                (SELECT COALESCE(SUM(LENGTH(content)), 0) FROM chapters) AS char_count
            """
        ).fetchone()
        recent = conn.execute(
            """
            SELECT b.*, rp.chapter_id, rp.updated_at
            FROM books b
            LEFT JOIN reading_progress rp ON rp.book_id = b.id
            ORDER BY COALESCE(rp.updated_at, b.created_at) DESC
            LIMIT 8
            """
        ).fetchall()
    return templates.TemplateResponse("home.html", {"request": request, "stats": stats, "recent": recent})


@app.get("/books")
def books(request: Request, q: str = "", dynasty: str = "", category: str = ""):
    sql = """
        SELECT b.*, COUNT(c.id) AS chapter_count
        FROM books b
        LEFT JOIN chapters c ON c.book_id = b.id
        WHERE 1 = 1
    """
    params: list[str] = []
    if q:
        sql += " AND (b.title LIKE ? OR b.author LIKE ? OR b.description LIKE ?)"
        params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])
    if dynasty:
        sql += " AND b.dynasty = ?"
        params.append(dynasty)
    if category:
        sql += " AND b.category = ?"
        params.append(category)
    sql += " GROUP BY b.id ORDER BY b.category, b.dynasty, b.title"

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
        dynasties = conn.execute("SELECT DISTINCT dynasty FROM books WHERE dynasty != '' ORDER BY dynasty").fetchall()
        categories = conn.execute("SELECT DISTINCT category FROM books WHERE category != '' ORDER BY category").fetchall()
    return templates.TemplateResponse(
        "books.html",
        {
            "request": request,
            "books": rows,
            "q": q,
            "dynasty": dynasty,
            "category": category,
            "dynasties": dynasties,
            "categories": categories,
        },
    )


@app.get("/books/{book_id}")
def book_detail(request: Request, book_id: int):
    with get_conn() as conn:
        book = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if not book:
            raise HTTPException(status_code=404, detail="Book not found")
        chapters = conn.execute(
            "SELECT id, title, author, chapter_order FROM chapters WHERE book_id = ? ORDER BY chapter_order LIMIT 500",
            (book_id,),
        ).fetchall()
        chapter_count = conn.execute("SELECT COUNT(*) AS count FROM chapters WHERE book_id = ?", (book_id,)).fetchone()
    return templates.TemplateResponse(
        "book_detail.html",
        {"request": request, "book": book, "chapters": chapters, "chapter_count": chapter_count["count"]},
    )


@app.get("/read/{chapter_id}")
def read_chapter(request: Request, chapter_id: int, highlight: str = ""):
    with get_conn() as conn:
        chapter = conn.execute("SELECT * FROM chapters WHERE id = ?", (chapter_id,)).fetchone()
        if not chapter:
            raise HTTPException(status_code=404, detail="Chapter not found")
        book = conn.execute("SELECT * FROM books WHERE id = ?", (chapter["book_id"],)).fetchone()
        chapters = conn.execute(
            "SELECT id, title, chapter_order FROM chapters WHERE book_id = ? ORDER BY chapter_order LIMIT 500",
            (book["id"],),
        ).fetchall()
        prev_chapter = conn.execute(
            "SELECT id FROM chapters WHERE book_id = ? AND chapter_order < ? ORDER BY chapter_order DESC LIMIT 1",
            (book["id"], chapter["chapter_order"]),
        ).fetchone()
        next_chapter = conn.execute(
            "SELECT id FROM chapters WHERE book_id = ? AND chapter_order > ? ORDER BY chapter_order ASC LIMIT 1",
            (book["id"], chapter["chapter_order"]),
        ).fetchone()
        conn.execute(
            """
            INSERT INTO reading_progress(book_id, chapter_id, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(book_id) DO UPDATE SET chapter_id = excluded.chapter_id, updated_at = CURRENT_TIMESTAMP
            """,
            (book["id"], chapter_id),
        )
    return templates.TemplateResponse(
        "reader.html",
        {
            "request": request,
            "book": book,
            "chapter": chapter,
            "chapters": chapters,
            "prev_chapter": prev_chapter,
            "next_chapter": next_chapter,
            "highlight": highlight,
        },
    )


@app.get("/search")
def search(request: Request, q: str = "", mode: str = "fts", book_id: int | None = None):
    results = []
    with get_conn() as conn:
        book_options = conn.execute("SELECT id, title FROM books ORDER BY title").fetchall()
        if q:
            if mode == "exact":
                sql = """
                    SELECT b.title AS book_title, b.dynasty, c.id AS chapter_id,
                           c.title AS chapter_title, c.author, c.content
                    FROM chapters c
                    JOIN books b ON b.id = c.book_id
                    WHERE c.content LIKE ?
                """
                params: list[object] = [f"%{q}%"]
                if book_id:
                    sql += " AND b.id = ?"
                    params.append(book_id)
                sql += " ORDER BY b.title, c.chapter_order LIMIT 100"
                rows = conn.execute(sql, params).fetchall()
                results = [dict(row) | {"snippet": make_snippet(row["content"], q)} for row in rows]
            else:
                sql = """
                    SELECT b.title AS book_title, b.dynasty, c.id AS chapter_id,
                           c.title AS chapter_title, c.author,
                           snippet(chapter_fts, 2, '<mark>', '</mark>', '...', 28) AS snippet
                    FROM chapter_fts
                    JOIN chapters c ON c.id = chapter_fts.rowid
                    JOIN books b ON b.id = c.book_id
                    WHERE chapter_fts MATCH ?
                """
                params = [q]
                if book_id:
                    sql += " AND b.id = ?"
                    params.append(book_id)
                sql += " ORDER BY rank LIMIT 100"
                results = conn.execute(sql, params).fetchall()
    return templates.TemplateResponse(
        "search.html",
        {"request": request, "q": q, "mode": mode, "book_id": book_id, "books": book_options, "results": results},
    )


@app.get("/import")
def import_page(request: Request):
    return templates.TemplateResponse("import.html", {"request": request, "message": "", "summary": None})


@app.post("/import/chinese-poetry")
def import_chinese_poetry_route(
    request: Request,
    source_path: str = Form("data/sources/chinese-poetry"),
    limit: int = Form(1000),
    replace: bool = Form(False),
):
    target = Path(source_path)
    if not target.is_absolute():
        target = BASE_DIR / target
    try:
        summary = import_chinese_poetry(target, limit=limit if limit > 0 else None, replace=replace)
        message = f"导入完成，共 {sum(summary.values())} 个篇章。"
    except Exception as exc:
        summary = None
        message = f"导入失败：{exc}"
    return templates.TemplateResponse("import.html", {"request": request, "message": message, "summary": summary})


@app.post("/bookmark/{chapter_id}")
def bookmark(chapter_id: int):
    with get_conn() as conn:
        chapter = conn.execute("SELECT book_id FROM chapters WHERE id = ?", (chapter_id,)).fetchone()
        if not chapter:
            raise HTTPException(status_code=404, detail="Chapter not found")
        conn.execute("INSERT INTO bookmarks(book_id, chapter_id) VALUES (?, ?)", (chapter["book_id"], chapter_id))
    return RedirectResponse(f"/read/{chapter_id}", status_code=303)


def make_snippet(content: str, query: str, radius: int = 56) -> str:
    pos = content.find(query)
    if pos < 0:
        return content[: radius * 2]
    start = max(0, pos - radius)
    end = min(len(content), pos + len(query) + radius)
    return ("..." if start else "") + content[start:end].replace(query, f"<mark>{query}</mark>") + ("..." if end < len(content) else "")
