"""Build a 100% static, zero-DB deployment bundle for 'Ясная классика' (portal/dist/).

Usage:
    python export_static.py [--db books.db] [--out dist] [--site-url https://books.cm4ker.ru]

Produces:
    dist/
      index.html                    (static-mode meta tag + OG tags)
      favicon.ico
      .htaccess                     (gzip, MIME types, caching, CSP headers)
      static/
        app.js, styles.css, favicon.svg, fonts/YasnayaInline.woff2, img/*.webp, img/logo.svg
      data/
        books.json                  (catalog + chapter lists for instant homepage & TOC)
        chapters/<book>/<ch>.json   (on-demand per-chapter payloads)
        search/manifest.json        (lazy-loaded compact search shards)
        search/<shard>.json
"""
import argparse
import json
from pathlib import Path
import shutil
import sqlite3

from PIL import Image

import db

PORTAL_DIR = Path(__file__).resolve().parent
STATIC_SRC = PORTAL_DIR / "static"
DEFAULT_OUT = PORTAL_DIR / "dist"
DEFAULT_SITE_URL = "https://books.cm4ker.ru"

SEARCH_SHARD_MAX_PARAS = 1400
WEBP_MAX_WIDTH = 960
WEBP_QUALITY = 84


def _to_webp_url(url: str | None) -> str | None:
    if not url or not isinstance(url, str):
        return url
    if url.lower().endswith(".jpg") or url.lower().endswith(".jpeg"):
        return url.rsplit(".", 1)[0] + ".webp"
    return url


def _write_json(path: Path, data) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.write_bytes(raw)
    return len(raw)


def _export_static_assets(out_dir: Path, site_url: str) -> tuple[int, int]:
    """Copy static assets, convert heavy JPG covers/banners to WebP, inject static meta."""
    static_dst = out_dir / "static"
    static_dst.mkdir(parents=True, exist_ok=True)

    jpg_bytes_before = 0
    webp_bytes_after = 0

    for src in STATIC_SRC.rglob("*"):
        if src.is_dir():
            continue
        rel = src.relative_to(STATIC_SRC)

        # Skip index.html here — written to root dist/index.html with static meta
        if rel == Path("index.html"):
            continue

        # Convert JPG/JPEG images to optimized WebP
        if src.suffix.lower() in (".jpg", ".jpeg"):
            jpg_bytes_before += src.stat().st_size
            dst = static_dst / rel.with_suffix(".webp")
            dst.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(src) as im:
                im = im.convert("RGB")
                if im.width > WEBP_MAX_WIDTH:
                    new_h = int(round(im.height * WEBP_MAX_WIDTH / im.width))
                    im = im.resize((WEBP_MAX_WIDTH, new_h), Image.LANCZOS)
                im.save(dst, "WEBP", quality=WEBP_QUALITY, method=6)
            webp_bytes_after += dst.stat().st_size
            continue

        dst = static_dst / rel
        dst.parent.mkdir(parents=True, exist_ok=True)

        if rel == Path("styles.css"):
            css = src.read_text(encoding="utf-8").replace(
                "/static/img/hero_alchemy.jpg", "/static/img/hero_alchemy.webp"
            )
            dst.write_text(css, encoding="utf-8")
        else:
            shutil.copy2(src, dst)

    # Copy favicon.ico to web root as well
    fav_src = STATIC_SRC / "favicon.ico"
    if fav_src.exists():
        shutil.copy2(fav_src, out_dir / "favicon.ico")

    # Build root index.html with static-mode marker and clean OG metadata
    html = (STATIC_SRC / "index.html").read_text(encoding="utf-8")
    meta_block = (
        '  <meta name="yk-static" content="1">\n'
        '  <meta name="description" content="Мировая классика в 6 режимах чтения: от оригинала XIX века и ясного современного русского до пацанского, корпоративного IT и зумерского — со сносками и шпаргалкой по героям.">\n'
        '  <meta property="og:type" content="website">\n'
        '  <meta property="og:title" content="Ясная классика — Живая библиотека">\n'
        '  <meta property="og:description" content="Переключай любую страницу на лету между 6 режимами чтения без потери смысла.">\n'
        f'  <meta property="og:url" content="{site_url.rstrip("/")}/">\n'
        f'  <meta property="og:image" content="{site_url.rstrip("/")}/static/img/hero_alchemy.webp">\n'
    )
    html = html.replace(
        '  <title>Ясная классика — Живая библиотека</title>\n',
        '  <title>Ясная классика — Живая библиотека</title>\n' + meta_block,
        1,
    )
    (out_dir / "index.html").write_text(html, encoding="utf-8")

    # Generate Apache/shared-hosting .htaccess (gzip, MIME, cache, security headers)
    htaccess = """# Ясная классика — статическая сборка без БД
DirectoryIndex index.html
Options -Indexes

<IfModule mod_mime.c>
  AddType font/woff2 .woff2
  AddType image/webp .webp
  AddType image/svg+xml .svg
  AddType application/json .json
</IfModule>

<IfModule mod_deflate.c>
  AddOutputFilterByType DEFLATE text/html text/plain text/css application/javascript application/json image/svg+xml
</IfModule>

<IfModule mod_expires.c>
  ExpiresActive On
  ExpiresByType font/woff2 "access plus 1 year"
  ExpiresByType image/webp "access plus 30 days"
  ExpiresByType image/png "access plus 30 days"
  ExpiresByType image/svg+xml "access plus 30 days"
  ExpiresByType image/x-icon "access plus 30 days"
  ExpiresByType text/css "access plus 7 days"
  ExpiresByType application/javascript "access plus 7 days"
  ExpiresByType application/json "access plus 1 day"
  ExpiresByType text/html "access plus 0 seconds"
</IfModule>

<IfModule mod_headers.c>
  Header always set X-Content-Type-Options "nosniff"
  Header always set X-Frame-Options "DENY"
  Header always set Referrer-Policy "strict-origin-when-cross-origin"
  Header always set Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
  <FilesMatch "\\.(html)$">
    Header set Cache-Control "no-cache, must-revalidate"
  </FilesMatch>
</IfModule>
"""
    (out_dir / ".htaccess").write_text(htaccess, encoding="utf-8")

    return jpg_bytes_before, webp_bytes_after


def export_static(db_path: Path, out_dir: Path, site_url: str) -> None:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    jpg_before, webp_after = _export_static_assets(out_dir, site_url)

    books_raw = db.list_books(db_path)
    catalog_books: list[dict] = []
    total_chapters = 0
    total_paras = 0
    chapters_bytes = 0
    search_shards: list[str] = []
    search_bytes = 0

    for b in books_raw:
        bid = b["id"]
        detail = db.get_book_detail(bid, db_path)
        if not detail:
            continue

        chapters_meta = []
        for ch in detail["chapters"]:
            chapters_meta.append(
                {
                    "chapter_id": ch["chapter_id"],
                    "chapter_index": ch["chapter_index"],
                    "title": ch["title"],
                    "scene_url": _to_webp_url(ch["scene_url"]),
                    "xray_count": ch["xray_count"],
                }
            )

        catalog_books.append(
            {
                "id": bid,
                "title": b["title"],
                "author": b["author"],
                "year": b["year"],
                "genre_label": b["genre_label"],
                "tagline": b["tagline"],
                "epigraph": b["epigraph"],
                "source_lang": b["source_lang"],
                "license": b["license"],
                "cover_url": _to_webp_url(b["cover_url"]),
                "banner_url": _to_webp_url(b["banner_url"]),
                "accent_color": b["accent_color"],
                "total_chapters": b["total_chapters"],
                "total_paragraphs": b["total_paragraphs"],
                "total_chars": b["total_chars"],
                "is_demo": b["is_demo"],
                "para_count": b["para_count"],
                "chapters": chapters_meta,
            }
        )

        # Export per-chapter JSONs and collect compact search rows
        book_search_rows: list[list[str]] = []
        for ch in chapters_meta:
            cid = ch["chapter_id"]
            payload = db.get_chapter_payload(bid, cid, db_path)
            if not payload:
                continue
            payload["scene_url"] = _to_webp_url(payload.get("scene_url"))
            chapters_bytes += _write_json(
                out_dir / "data" / "chapters" / bid / f"{cid}.json", payload
            )
            total_chapters += 1
            for p in payload["paragraphs"]:
                total_paras += 1
                book_search_rows.append(
                    [
                        bid,
                        cid,
                        p["para_id"],
                        p["modern"],
                        p["gentle"],
                        p["original"],
                        p["patsan"],
                        p["corp"],
                        p["zoomer"],
                    ]
                )

        # Split large books (e.g. 361-chapter War & Peace) into balanced search shards
        if len(book_search_rows) <= SEARCH_SHARD_MAX_PARAS:
            shard_name = f"{bid}.json"
            search_shards.append(shard_name)
            search_bytes += _write_json(out_dir / "data" / "search" / shard_name, book_search_rows)
        else:
            part = 1
            for off in range(0, len(book_search_rows), SEARCH_SHARD_MAX_PARAS):
                shard_name = f"{bid}_p{part}.json"
                search_shards.append(shard_name)
                search_bytes += _write_json(
                    out_dir / "data" / "search" / shard_name,
                    book_search_rows[off : off + SEARCH_SHARD_MAX_PARAS],
                )
                part += 1

    catalog_bytes = _write_json(out_dir / "data" / "books.json", {"books": catalog_books})
    _write_json(out_dir / "data" / "search" / "manifest.json", {"shards": search_shards})

    # Total output size summary
    total_size = sum(p.stat().st_size for p in out_dir.rglob("*") if p.is_file())
    print(f"Static export complete -> {out_dir}")
    print(f"  Books: {len(catalog_books)} | Chapters: {total_chapters} | Paragraphs: {total_paras}")
    print(f"  Images: {jpg_before/1024/1024:.2f} MB JPG -> {webp_after/1024/1024:.2f} MB WebP ({100*(1 - webp_after/max(1,jpg_before)):.1f}% saved)")
    print(f"  data/books.json: {catalog_bytes/1024:.1f} KB")
    print(f"  data/chapters/:  {chapters_bytes/1024/1024:.2f} MB ({total_chapters} files)")
    print(f"  data/search/:    {search_bytes/1024/1024:.2f} MB ({len(search_shards)} lazy shards)")
    print(f"  TOTAL dist/:     {total_size/1024/1024:.2f} MB")


def main() -> None:
    parser = argparse.ArgumentParser(description="Export 'Ясная классика' portal to pure static dist/")
    parser.add_argument("--db", type=Path, default=db.DB_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--site-url", default=DEFAULT_SITE_URL)
    args = parser.parse_args()
    export_static(args.db, args.out, args.site_url)


if __name__ == "__main__":
    main()
