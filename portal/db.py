"""SQLite database schema and query helpers for the 'Ясная классика' book portal."""
from contextlib import contextmanager
import json
import math
from pathlib import Path
import sqlite3
from typing import Iterator

PORTAL_DIR = Path(__file__).resolve().parent
DB_PATH = PORTAL_DIR / "books.db"

ALLOWED_MODES: frozenset[str] = frozenset(
    {"original", "gentle", "modern", "patsan", "corp", "zoomer"}
)
SEARCH_STYLE_PRIORITY: tuple[str, ...] = (
    "modern",
    "gentle",
    "original",
    "patsan",
    "corp",
    "zoomer",
)
MAX_BOOKMARKS = 500
MAX_QUOTE_LEN = 2000
MAX_SEARCH_LEN = 100

_STYLE_CHECK_SQL = "style_mode IN ('original','gentle','modern','patsan','corp','zoomer')"


class NotFoundError(LookupError):
    """Raised when a referenced book, chapter, or paragraph does not exist."""


class LimitExceededError(RuntimeError):
    """Raised when a storage quota (such as max bookmarks) is reached."""


def _cf(value) -> str:
    return value.casefold() if isinstance(value, str) else ""


@contextmanager
def get_conn(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    """Open a configured SQLite connection, commit/rollback atomically, and always close."""
    conn = sqlite3.connect(db_path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.create_function("cf", 1, _cf, deterministic=True)
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def _migrate_user_tables(conn: sqlite3.Connection) -> None:
    """Upgrade bookmarks and reading_progress to enforce CHECK/UNIQUE/FK constraints."""
    bm_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'bookmarks'"
    ).fetchone()
    bm_sql = (bm_row["sql"] or "") if bm_row else ""
    if (
        _STYLE_CHECK_SQL not in bm_sql
        or "UNIQUE(book_id, chapter_id, para_id, style_mode)" not in bm_sql
        or "REFERENCES chapters(book_id, chapter_id)" not in bm_sql
    ):
        conn.execute(
            f"""
            CREATE TABLE bookmarks_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id TEXT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_id TEXT NOT NULL,
                para_id TEXT NOT NULL,
                style_mode TEXT NOT NULL CHECK ({_STYLE_CHECK_SQL}),
                quote_text TEXT NOT NULL CHECK (
                    length(trim(quote_text)) > 0 AND length(quote_text) <= {MAX_QUOTE_LEN}
                ),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(book_id, chapter_id, para_id, style_mode),
                FOREIGN KEY (book_id, chapter_id)
                    REFERENCES chapters(book_id, chapter_id) ON DELETE CASCADE,
                FOREIGN KEY (book_id, para_id)
                    REFERENCES paragraphs(book_id, para_id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            f"""
            INSERT OR IGNORE INTO bookmarks_new (
                id, book_id, chapter_id, para_id, style_mode, quote_text, created_at
            )
            SELECT bm.id, bm.book_id, bm.chapter_id, bm.para_id, bm.style_mode,
                   substr(bm.quote_text, 1, {MAX_QUOTE_LEN}),
                   COALESCE(bm.created_at, CURRENT_TIMESTAMP)
            FROM bookmarks bm
            JOIN chapters c
              ON c.book_id = bm.book_id AND c.chapter_id = bm.chapter_id
            JOIN paragraphs p
              ON p.book_id = bm.book_id AND p.chapter_id = bm.chapter_id AND p.para_id = bm.para_id
            WHERE bm.style_mode IN ('original','gentle','modern','patsan','corp','zoomer')
              AND length(trim(bm.quote_text)) > 0
            ORDER BY bm.created_at DESC, bm.id DESC
            LIMIT {MAX_BOOKMARKS}
            """
        )
        conn.execute("DROP TABLE bookmarks")
        conn.execute("ALTER TABLE bookmarks_new RENAME TO bookmarks")

    rp_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'reading_progress'"
    ).fetchone()
    rp_sql = (rp_row["sql"] or "") if rp_row else ""
    if (
        _STYLE_CHECK_SQL not in rp_sql
        or "scroll_pct >= 0 AND scroll_pct <= 100" not in rp_sql
        or "REFERENCES chapters(book_id, chapter_id)" not in rp_sql
    ):
        conn.execute(
            f"""
            CREATE TABLE reading_progress_new (
                book_id TEXT PRIMARY KEY REFERENCES books(id) ON DELETE CASCADE,
                chapter_id TEXT NOT NULL,
                style_mode TEXT NOT NULL DEFAULT 'modern' CHECK ({_STYLE_CHECK_SQL}),
                scroll_pct REAL NOT NULL DEFAULT 0 CHECK (scroll_pct >= 0 AND scroll_pct <= 100),
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (book_id, chapter_id)
                    REFERENCES chapters(book_id, chapter_id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO reading_progress_new (
                book_id, chapter_id, style_mode, scroll_pct, updated_at
            )
            SELECT rp.book_id,
                   rp.chapter_id,
                   CASE
                       WHEN rp.style_mode IN ('original','gentle','modern','patsan','corp','zoomer')
                       THEN rp.style_mode
                       ELSE 'modern'
                   END,
                   CASE
                       WHEN typeof(rp.scroll_pct) IN ('integer', 'real')
                            AND rp.scroll_pct >= 0 AND rp.scroll_pct <= 100
                       THEN rp.scroll_pct
                       ELSE 0
                   END,
                   COALESCE(rp.updated_at, CURRENT_TIMESTAMP)
            FROM reading_progress rp
            JOIN chapters c
              ON c.book_id = rp.book_id AND c.chapter_id = rp.chapter_id
            """
        )
        conn.execute("DROP TABLE reading_progress")
        conn.execute("ALTER TABLE reading_progress_new RENAME TO reading_progress")


def init_db(db_path: Path = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS books (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                year TEXT,
                profile TEXT NOT NULL,
                genre_label TEXT,
                tagline TEXT,
                epigraph TEXT,
                source_lang TEXT,
                license TEXT,
                cover_url TEXT,
                banner_url TEXT,
                accent_color TEXT DEFAULT '#c88b4b',
                model_name TEXT,
                total_chapters INTEGER DEFAULT 0,
                total_paragraphs INTEGER DEFAULT 0,
                total_chars INTEGER DEFAULT 0,
                avg_meaning REAL DEFAULT 0,
                avg_readability REAL DEFAULT 0,
                is_demo INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chapters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id TEXT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_id TEXT NOT NULL,
                chapter_index INTEGER NOT NULL,
                title TEXT NOT NULL,
                recap TEXT,
                voice_and_tone TEXT,
                style_guardrails_json TEXT,
                xray_json TEXT NOT NULL,
                stats_json TEXT,
                scene_url TEXT,
                UNIQUE(book_id, chapter_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS paragraphs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id TEXT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_id TEXT NOT NULL,
                para_id TEXT NOT NULL,
                para_index INTEGER NOT NULL,
                is_epigraph INTEGER DEFAULT 0,
                original TEXT NOT NULL,
                gentle TEXT NOT NULL,
                modern TEXT NOT NULL,
                patsan TEXT NOT NULL,
                corp TEXT NOT NULL,
                zoomer TEXT NOT NULL,
                footnotes_json TEXT NOT NULL,
                xray_refs_json TEXT NOT NULL,
                critic_json TEXT,
                styles_critic_json TEXT,
                UNIQUE(book_id, para_id)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_chapters_book ON chapters(book_id, chapter_index)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_paras_book_ch ON paragraphs(book_id, chapter_id, para_index)")
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS bookmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id TEXT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_id TEXT NOT NULL,
                para_id TEXT NOT NULL,
                style_mode TEXT NOT NULL CHECK ({_STYLE_CHECK_SQL}),
                quote_text TEXT NOT NULL CHECK (
                    length(trim(quote_text)) > 0 AND length(quote_text) <= {MAX_QUOTE_LEN}
                ),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(book_id, chapter_id, para_id, style_mode),
                FOREIGN KEY (book_id, chapter_id)
                    REFERENCES chapters(book_id, chapter_id) ON DELETE CASCADE,
                FOREIGN KEY (book_id, para_id)
                    REFERENCES paragraphs(book_id, para_id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS reading_progress (
                book_id TEXT PRIMARY KEY REFERENCES books(id) ON DELETE CASCADE,
                chapter_id TEXT NOT NULL,
                style_mode TEXT NOT NULL DEFAULT 'modern' CHECK ({_STYLE_CHECK_SQL}),
                scroll_pct REAL NOT NULL DEFAULT 0 CHECK (scroll_pct >= 0 AND scroll_pct <= 100),
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (book_id, chapter_id)
                    REFERENCES chapters(book_id, chapter_id) ON DELETE CASCADE
            )
            """
        )
        _migrate_user_tables(conn)


def list_books(db_path: Path = DB_PATH) -> list[dict]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT b.id,
                   b.title,
                   b.author,
                   b.year,
                   b.genre_label,
                   b.tagline,
                   b.epigraph,
                   b.source_lang,
                   b.license,
                   b.cover_url,
                   b.banner_url,
                   b.accent_color,
                   b.total_chapters,
                   b.total_paragraphs,
                   b.total_chars,
                   b.is_demo,
                   (SELECT COUNT(*) FROM paragraphs p WHERE p.book_id = b.id) AS para_count,
                   rp.chapter_id AS last_chapter_id,
                   rp.style_mode AS last_style_mode,
                   rp.scroll_pct AS last_scroll_pct
            FROM books b
            LEFT JOIN reading_progress rp ON rp.book_id = b.id
            ORDER BY b.is_demo ASC, b.created_at ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def get_book_detail(book_id: str, db_path: Path = DB_PATH) -> dict | None:
    with get_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, title, author, year, genre_label, tagline, epigraph,
                   source_lang, license, cover_url, banner_url, accent_color,
                   total_chapters, total_paragraphs, total_chars, is_demo
            FROM books
            WHERE id = ?
            """,
            (book_id,),
        ).fetchone()
        if not row:
            return None
        book = dict(row)
        chs = conn.execute(
            """
            SELECT chapter_id, chapter_index, title, scene_url,
                   json_array_length(xray_json) AS xray_count
            FROM chapters
            WHERE book_id = ?
            ORDER BY chapter_index ASC
            """,
            (book_id,),
        ).fetchall()
        book["chapters"] = [
            {
                "chapter_id": c["chapter_id"],
                "chapter_index": c["chapter_index"],
                "title": c["title"],
                "scene_url": c["scene_url"],
                "xray_count": c["xray_count"],
            }
            for c in chs
        ]
        prog = conn.execute(
            """
            SELECT book_id, chapter_id, style_mode, scroll_pct, updated_at
            FROM reading_progress
            WHERE book_id = ?
            """,
            (book_id,),
        ).fetchone()
        book["progress"] = dict(prog) if prog else None
        return book


def get_chapter_payload(book_id: str, chapter_id: str, db_path: Path = DB_PATH) -> dict | None:
    with get_conn(db_path) as conn:
        ch = conn.execute(
            """
            SELECT chapter_id, chapter_index, title, scene_url, xray_json
            FROM chapters
            WHERE book_id = ? AND chapter_id = ?
            """,
            (book_id, chapter_id),
        ).fetchone()
        if not ch:
            return None
        paras = conn.execute(
            """
            SELECT para_id, para_index, is_epigraph,
                   original, gentle, modern, patsan, corp, zoomer,
                   footnotes_json, xray_refs_json
            FROM paragraphs
            WHERE book_id = ? AND chapter_id = ?
            ORDER BY para_index ASC
            """,
            (book_id, chapter_id),
        ).fetchall()
        return {
            "book_id": book_id,
            "chapter_id": ch["chapter_id"],
            "chapter_index": ch["chapter_index"],
            "title": ch["title"],
            "scene_url": ch["scene_url"],
            "xray_entities": json.loads(ch["xray_json"]),
            "paragraphs": [
                {
                    "para_id": p["para_id"],
                    "para_index": p["para_index"],
                    "is_epigraph": bool(p["is_epigraph"]),
                    "original": p["original"],
                    "gentle": p["gentle"],
                    "modern": p["modern"],
                    "patsan": p["patsan"],
                    "corp": p["corp"],
                    "zoomer": p["zoomer"],
                    "footnotes": json.loads(p["footnotes_json"]),
                    "xray_refs": json.loads(p["xray_refs_json"]),
                }
                for p in paras
            ],
        }


def save_progress(
    book_id: str,
    chapter_id: str,
    style_mode: str,
    scroll_pct: float,
    db_path: Path = DB_PATH,
) -> bool:
    if style_mode not in ALLOWED_MODES:
        raise ValueError("Invalid style_mode")
    if isinstance(scroll_pct, bool) or not isinstance(scroll_pct, (int, float)):
        raise ValueError("Invalid scroll_pct")
    pct = float(scroll_pct)
    if not math.isfinite(pct) or pct < 0.0 or pct > 100.0:
        raise ValueError("scroll_pct out of range")

    with get_conn(db_path) as conn:
        exists = conn.execute(
            "SELECT 1 FROM chapters WHERE book_id = ? AND chapter_id = ?",
            (book_id, chapter_id),
        ).fetchone()
        if not exists:
            return False
        conn.execute(
            """
            INSERT INTO reading_progress (book_id, chapter_id, style_mode, scroll_pct, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(book_id) DO UPDATE SET
                chapter_id = excluded.chapter_id,
                style_mode = excluded.style_mode,
                scroll_pct = excluded.scroll_pct,
                updated_at = CURRENT_TIMESTAMP
            """,
            (book_id, chapter_id, style_mode, pct),
        )
        return True


def list_bookmarks(db_path: Path = DB_PATH) -> list[dict]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT bm.id, bm.book_id, bm.chapter_id, bm.para_id,
                   bm.style_mode, bm.quote_text, bm.created_at,
                   b.title AS book_title, b.author AS book_author,
                   c.title AS chapter_title
            FROM bookmarks bm
            JOIN books b ON b.id = bm.book_id
            LEFT JOIN chapters c ON c.book_id = bm.book_id AND c.chapter_id = bm.chapter_id
            ORDER BY bm.created_at DESC, bm.id DESC
            LIMIT 50
            """
        ).fetchall()
        return [dict(r) for r in rows]


def add_bookmark(
    book_id: str,
    chapter_id: str,
    para_id: str,
    style_mode: str,
    quote_text: str,
    db_path: Path = DB_PATH,
) -> tuple[int, bool]:
    """Insert or deduplicate a bookmark. Returns (bookmark_id, created)."""
    if style_mode not in ALLOWED_MODES:
        raise ValueError("Invalid style_mode")
    if not isinstance(quote_text, str):
        raise ValueError("Invalid quote_text")
    cleaned_quote = quote_text.strip()
    if not cleaned_quote or len(cleaned_quote) > MAX_QUOTE_LEN:
        raise ValueError("Invalid quote_text length")

    with get_conn(db_path) as conn:
        exists = conn.execute(
            "SELECT 1 FROM paragraphs WHERE book_id = ? AND chapter_id = ? AND para_id = ?",
            (book_id, chapter_id, para_id),
        ).fetchone()
        if not exists:
            raise NotFoundError("Paragraph not found")

        # Atomic deduplication: updating first acquires SQLite's write lock cleanly.
        upd = conn.execute(
            """
            UPDATE bookmarks
            SET quote_text = ?, created_at = CURRENT_TIMESTAMP
            WHERE book_id = ? AND chapter_id = ? AND para_id = ? AND style_mode = ?
            """,
            (cleaned_quote, book_id, chapter_id, para_id, style_mode),
        )
        if upd.rowcount > 0:
            row = conn.execute(
                """
                SELECT id FROM bookmarks
                WHERE book_id = ? AND chapter_id = ? AND para_id = ? AND style_mode = ?
                """,
                (book_id, chapter_id, para_id, style_mode),
            ).fetchone()
            return int(row["id"]), False

        total = conn.execute("SELECT COUNT(*) AS cnt FROM bookmarks").fetchone()["cnt"]
        if total >= MAX_BOOKMARKS:
            raise LimitExceededError("Bookmark limit reached")

        try:
            cur = conn.execute(
                """
                INSERT INTO bookmarks (book_id, chapter_id, para_id, style_mode, quote_text)
                VALUES (?, ?, ?, ?, ?)
                """,
                (book_id, chapter_id, para_id, style_mode, cleaned_quote),
            )
            return int(cur.lastrowid), True
        except sqlite3.IntegrityError:
            row = conn.execute(
                """
                SELECT id FROM bookmarks
                WHERE book_id = ? AND chapter_id = ? AND para_id = ? AND style_mode = ?
                """,
                (book_id, chapter_id, para_id, style_mode),
            ).fetchone()
            if row:
                return int(row["id"]), False
            raise


def delete_bookmark(bm_id: int, db_path: Path = DB_PATH) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM bookmarks WHERE id = ?", (bm_id,))
        return cur.rowcount > 0


def _build_snippet(text: str, query_cf: str, max_len: int = 220) -> str:
    text = text.strip()
    if len(text) <= max_len:
        return text

    lowered = text.casefold()
    pos = lowered.find(query_cf)
    if pos < 0:
        pos = 0
    else:
        pos = min(pos, max(0, len(text) - 1))

    start = max(0, pos - 60)
    if start > 0:
        sp = text.find(" ", start, min(len(text), start + 24))
        if sp != -1 and sp < pos:
            start = sp + 1

    end = min(len(text), start + max_len)
    if end < len(text):
        sp = text.rfind(" ", max(start, end - 28), end)
        if sp > start + 20:
            end = sp

    chunk = text[start:end].strip()
    if start > 0:
        chunk = "…" + chunk.lstrip(".,;:!?…—–- ")
    if end < len(text):
        chunk = chunk.rstrip(".,;:!?…—–- ") + "…"
    return chunk


def search_library(query: str, db_path: Path = DB_PATH) -> list[dict]:
    cleaned = query.strip()
    if len(cleaned) < 2:
        return []
    if len(cleaned) > MAX_SEARCH_LEN:
        raise ValueError("Search query too long")

    q_cf = cleaned.casefold()
    escaped = q_cf.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"

    with get_conn(db_path) as conn:
        rows = conn.execute(
            r"""
            SELECT p.book_id,
                   b.title AS book_title,
                   p.chapter_id,
                   c.title AS chapter_title,
                   p.para_id,
                   p.original,
                   p.gentle,
                   p.modern,
                   p.patsan,
                   p.corp,
                   p.zoomer
            FROM paragraphs p
            JOIN books b ON b.id = p.book_id
            JOIN chapters c ON c.book_id = p.book_id AND c.chapter_id = p.chapter_id
            WHERE cf(p.original) LIKE ? ESCAPE '\'
               OR cf(p.gentle)   LIKE ? ESCAPE '\'
               OR cf(p.modern)   LIKE ? ESCAPE '\'
               OR cf(p.patsan)   LIKE ? ESCAPE '\'
               OR cf(p.corp)     LIKE ? ESCAPE '\'
               OR cf(p.zoomer)   LIKE ? ESCAPE '\'
            ORDER BY b.is_demo ASC, c.chapter_index ASC, p.para_index ASC
            LIMIT 25
            """,
            (pattern, pattern, pattern, pattern, pattern, pattern),
        ).fetchall()

        results: list[dict] = []
        for r in rows:
            matched_style = "modern"
            matched_text = r["modern"]
            for style_key in SEARCH_STYLE_PRIORITY:
                candidate = r[style_key]
                if isinstance(candidate, str) and q_cf in candidate.casefold():
                    matched_style = style_key
                    matched_text = candidate
                    break
            results.append(
                {
                    "book_id": r["book_id"],
                    "book_title": r["book_title"],
                    "chapter_id": r["chapter_id"],
                    "chapter_title": r["chapter_title"],
                    "para_id": r["para_id"],
                    "matched_style": matched_style,
                    "snippet": _build_snippet(matched_text, q_cf),
                    "modern": r["modern"],
                    "original": r["original"],
                }
            )
        return results
