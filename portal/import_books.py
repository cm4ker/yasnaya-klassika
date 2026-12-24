"""Import processed book JSONs (full books & demo excerpts) into portal/books.db."""
import json
from pathlib import Path
from db import DB_PATH, get_conn, init_db

ROOT = Path(__file__).resolve().parent.parent
OUT_GEMMA4 = ROOT / "output_gemma4"
OUT_REF = ROOT / "output"

BOOK_CATALOG_META = {
    "queen_of_spades": {
        "genre_label": "Мистическая классика",
        "tagline": "Петербургский триллер о тайне трёх карт, азарте и безумии — с переводом всех французских вставок и шпаргалкой без спойлеров.",
        "cover_url": "/static/img/cover_queen_of_spades.jpg",
        "banner_url": "/static/img/scene_qosp_salon.jpg",
        "accent_color": "#c98b4b",
        "chapter_scenes": {"ch01": "/static/img/scene_qosp_salon.jpg"},
    },
    "ridiculous_man": {
        "genre_label": "Психология и философия",
        "tagline": "Исповедь человека на краю отчаяния, сон о безгрешной планете и главный нравственный вопрос Достоевского.",
        "cover_url": "/static/img/cover_ridiculous_man.jpg",
        "banner_url": "/static/img/cover_ridiculous_man.jpg",
        "accent_color": "#5d8ec2",
        "chapter_scenes": {},
    },
    "art_of_war": {
        "genre_label": "Стратегия · с EN оригинала",
        "tagline": "13 глав вечного трактата о стратегии и власти — прямой современный перевод с Public Domain оригинала и 3 дерзких ремикса.",
        "cover_url": "/static/img/cover_art_of_war.jpg",
        "banner_url": "/static/img/cover_art_of_war.jpg",
        "accent_color": "#c9963b",
        "chapter_scenes": {},
    },
    "canterville_ghost": {
        "genre_label": "Готическая комедия · с EN оригинала",
        "tagline": "Прагматичная американская семья покупает английский замок и доводит трёхсотлетнее привидение до нервного срыва.",
        "cover_url": "/static/img/cover_canterville_ghost.jpg",
        "banner_url": "/static/img/cover_canterville_ghost.jpg",
        "accent_color": "#9b72cf",
        "chapter_scenes": {},
    },
    "nos": {
        "genre_label": "Русская сатира · Абсурд",
        "tagline": "У майора Ковалёва сбегает собственный нос, надевает мундир статского советника и разъезжает по Петербургу.",
        "cover_url": "/static/img/cover_nos.jpg",
        "banner_url": "/static/img/cover_nos.jpg",
        "accent_color": "#b88a44",
        "chapter_scenes": {},
    },
    "lady_with_dog": {
        "genre_label": "Русская классика · Лирика",
        "tagline": "Курортный роман в Ялте, который внезапно переворачивает всю жизнь — тончайшая проза Чехова в 4 главах.",
        "cover_url": "/static/img/cover_lady_with_dog.jpg",
        "banner_url": "/static/img/cover_lady_with_dog.jpg",
        "accent_color": "#6f92b5",
        "chapter_scenes": {},
    },
    "call_of_cthulhu": {
        "genre_label": "Космический хоррор · с EN оригинала",
        "tagline": "Загадочный барельеф, культ в луизианских болотах и пробуждение древнего города Р'льеха в Тихом океане.",
        "cover_url": "/static/img/cover_call_of_cthulhu.jpg",
        "banner_url": "/static/img/cover_call_of_cthulhu.jpg",
        "accent_color": "#3d9478",
        "chapter_scenes": {},
    },
    "ivan_ilyich": {
        "genre_label": "Философская классика",
        "tagline": "История безупречной карьеры и внезапного прозрения на пороге смерти — одна из сильнейших повестей Толстого.",
        "cover_url": "/static/img/cover_ivan_ilyich.jpg",
        "banner_url": "/static/img/cover_ivan_ilyich.jpg",
        "accent_color": "#d4a259",
        "chapter_scenes": {},
    },
    "metamorphosis": {
        "genre_label": "Модернизм · с EN оригинала",
        "tagline": "Однажды утром Грегор Замза просыпается в своей постели гигантским насекомым — и больше всего переживает об опоздании на работу.",
        "cover_url": "/static/img/cover_metamorphosis.jpg",
        "banner_url": "/static/img/cover_metamorphosis.jpg",
        "accent_color": "#8c7a6b",
        "chapter_scenes": {},
    },
    "jekyll_hyde": {
        "genre_label": "Готический триллер · с EN оригинала",
        "tagline": "Ночной туманный Лондон, таинственный мистер Хайд и двойная природа человека в классическом триллере Стивенсона.",
        "cover_url": "/static/img/cover_jekyll_hyde.jpg",
        "banner_url": "/static/img/cover_jekyll_hyde.jpg",
        "accent_color": "#a84a5c",
        "chapter_scenes": {},
    },
    "war_and_peace": {
        "genre_label": "Фрагмент · Русская классика",
        "full_genre_label": "Русская эпопея · 4 тома + Эпилог",
        "tagline": "Знаменитый первый вечер в салоне Анны Павловны Шерер (июль 1805) — без боли от французских абзацев.",
        "full_tagline": "Полный роман-эпопея (4 тома и Эпилог, 361 глава) с переводом всех французских диалогов, сносками и шпаргалкой по героям без спойлеров.",
        "cover_url": "/static/img/cover_war_and_peace.jpg",
        "banner_url": "/static/img/cover_war_and_peace.jpg",
        "accent_color": "#b86b52",
        "chapter_scenes": {},
    },
    "marcus_aurelius": {
        "genre_label": "Фрагмент · Стоицизм",
        "tagline": "Книга II личного дневника римского императора на войне — ясный стоицизм без коуч-воды и архаики 1914 года.",
        "cover_url": "/static/img/cover_marcus_aurelius.jpg",
        "banner_url": "/static/img/cover_marcus_aurelius.jpg",
        "accent_color": "#7b9e89",
        "chapter_scenes": {},
    },
    "moby_dick": {
        "genre_label": "Фрагмент · с EN оригинала",
        "tagline": "Глава 1 «Миражи» («Зовите меня Измаил») — сочный прямой перевод с оригинала Мелвилла 1851 года.",
        "cover_url": "/static/img/cover_moby_dick.jpg",
        "banner_url": "/static/img/cover_moby_dick.jpg",
        "accent_color": "#4e89ae",
        "chapter_scenes": {},
    },
}

_XRAY_TEXT_FIXES: dict[str, list[tuple[str, str]]] = {
    "queen_of_spades": [
        (
            "считая неоправданным риск необходимым ради излишнего",
            "считая неоправданным рисковать необходимым ради излишнего",
        ),
    ],
}


def _clean_xray_entities(book_id: str, entities: list[dict]) -> list[dict]:
    fixes = _XRAY_TEXT_FIXES.get(book_id)
    if not fixes or not entities:
        return entities
    cleaned = []
    for ent in entities:
        item = dict(ent)
        summary = item.get("summary_no_spoilers")
        if isinstance(summary, str):
            for old, new in fixes:
                summary = summary.replace(old, new)
            item["summary_no_spoilers"] = summary
        cleaned.append(item)
    return cleaned


def _prune_removed_rows(conn, book_id: str, valid_chapters: list[str], valid_paras: list[str]) -> None:
    valid_p_set = set(valid_paras)
    existing_p = [
        r[0] for r in conn.execute("SELECT para_id FROM paragraphs WHERE book_id = ?", (book_id,)).fetchall()
    ]
    stale_p = [(book_id, pid) for pid in existing_p if pid not in valid_p_set]
    if stale_p:
        conn.executemany("DELETE FROM paragraphs WHERE book_id = ? AND para_id = ?", stale_p)

    valid_c_set = set(valid_chapters)
    existing_c = [
        r[0] for r in conn.execute("SELECT chapter_id FROM chapters WHERE book_id = ?", (book_id,)).fetchall()
    ]
    stale_c = [(book_id, cid) for cid in existing_c if cid not in valid_c_set]
    if stale_c:
        conn.executemany("DELETE FROM chapters WHERE book_id = ? AND chapter_id = ?", stale_c)


def import_full_book(json_path: Path, db_path: Path = DB_PATH) -> str:
    doc = json.loads(json_path.read_text(encoding="utf-8"))
    meta = doc["book_meta"]
    bid = meta["book_id"]
    bs = doc["book_summary"]
    cm = BOOK_CATALOG_META.get(bid, {})
    scenes = cm.get("chapter_scenes", {})

    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO books (
                id, title, author, year, profile, genre_label, tagline, epigraph,
                source_lang, license, cover_url, banner_url, accent_color, model_name,
                total_chapters, total_paragraphs, total_chars, avg_meaning, avg_readability, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title, author=excluded.author, year=excluded.year,
                profile=excluded.profile, genre_label=excluded.genre_label, tagline=excluded.tagline,
                epigraph=excluded.epigraph, source_lang=excluded.source_lang, license=excluded.license,
                cover_url=excluded.cover_url, banner_url=excluded.banner_url, accent_color=excluded.accent_color,
                model_name=excluded.model_name, total_chapters=excluded.total_chapters,
                total_paragraphs=excluded.total_paragraphs, total_chars=excluded.total_chars,
                avg_meaning=excluded.avg_meaning, avg_readability=excluded.avg_readability, is_demo=0
            """,
            (
                bid,
                meta["title"],
                meta["author"],
                meta.get("year", ""),
                meta.get("profile", "fiction_ru"),
                cm.get("full_genre_label") or cm.get("genre_label", "Классика"),
                cm.get("full_tagline") or cm.get("tagline", ""),
                meta.get("epigraph", ""),
                meta.get("source_lang", ""),
                meta.get("license", "Public Domain"),
                cm.get("cover_url", "/static/img/hero_alchemy.jpg"),
                cm.get("banner_url", "/static/img/hero_alchemy.jpg"),
                cm.get("accent_color", "#c98b4b"),
                bs.get("model", "Gemma-4-31B-it"),
                bs.get("completed_chapters", len(doc["chapters"])),
                bs.get("total_paragraphs", 0),
                bs.get("total_chars", 0),
                bs.get("avg_scores", {}).get("meaning_fidelity", 9.0),
                bs.get("avg_scores", {}).get("readability", 9.0),
            ),
        )

        valid_chapters: list[str] = []
        valid_paras: list[str] = []

        for ci, ch in enumerate(doc["chapters"]):
            cid = ch["chapter_id"]
            valid_chapters.append(cid)
            bible = ch.get("chapter_bible", {})
            xray_entities = _clean_xray_entities(bid, bible.get("xray_entities", []))
            conn.execute(
                """
                INSERT INTO chapters (
                    book_id, chapter_id, chapter_index, title, recap, voice_and_tone,
                    style_guardrails_json, xray_json, stats_json, scene_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(book_id, chapter_id) DO UPDATE SET
                    chapter_index=excluded.chapter_index,
                    title=excluded.title,
                    recap=excluded.recap,
                    voice_and_tone=excluded.voice_and_tone,
                    style_guardrails_json=excluded.style_guardrails_json,
                    xray_json=excluded.xray_json,
                    stats_json=excluded.stats_json,
                    scene_url=excluded.scene_url
                """,
                (
                    bid,
                    cid,
                    ci,
                    ch["chapter_title"],
                    bible.get("chapter_recap", ""),
                    bible.get("voice_and_tone", ""),
                    json.dumps(bible.get("style_guardrails", []), ensure_ascii=False),
                    json.dumps(xray_entities, ensure_ascii=False),
                    json.dumps(ch.get("chapter_stats", {}), ensure_ascii=False),
                    scenes.get(cid),
                ),
            )
            for pi, p in enumerate(ch["paragraphs"]):
                orig = p["original"]
                is_ep = 1 if (pi == 0 and orig.strip().startswith("Эпиграф:")) else 0
                st = p.get("styles", {})
                valid_paras.append(p["id"])
                conn.execute(
                    """
                    INSERT INTO paragraphs (
                        book_id, chapter_id, para_id, para_index, is_epigraph,
                        original, gentle, modern, patsan, corp, zoomer,
                        footnotes_json, xray_refs_json, critic_json, styles_critic_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(book_id, para_id) DO UPDATE SET
                        chapter_id=excluded.chapter_id,
                        para_index=excluded.para_index,
                        is_epigraph=excluded.is_epigraph,
                        original=excluded.original,
                        gentle=excluded.gentle,
                        modern=excluded.modern,
                        patsan=excluded.patsan,
                        corp=excluded.corp,
                        zoomer=excluded.zoomer,
                        footnotes_json=excluded.footnotes_json,
                        xray_refs_json=excluded.xray_refs_json,
                        critic_json=excluded.critic_json,
                        styles_critic_json=excluded.styles_critic_json
                    """,
                    (
                        bid,
                        cid,
                        p["id"],
                        pi,
                        is_ep,
                        orig,
                        p["gentle"],
                        p["modern"],
                        st.get("patsan", p["modern"]),
                        st.get("corp", p["modern"]),
                        st.get("zoomer", p["modern"]),
                        json.dumps(p.get("footnotes", []), ensure_ascii=False),
                        json.dumps(p.get("xray_refs", []), ensure_ascii=False),
                        json.dumps(p.get("critic", {}), ensure_ascii=False),
                        json.dumps(p.get("styles_critic", {}), ensure_ascii=False),
                    ),
                )

        _prune_removed_rows(conn, bid, valid_chapters, valid_paras)
    return bid


def import_demo_excerpt(json_path: Path, db_path: Path = DB_PATH) -> str:
    doc = json.loads(json_path.read_text(encoding="utf-8"))
    meta = doc["book_meta"]
    bid = meta["book_id"]
    ps = doc.get("pipeline_summary", {})
    bible = doc.get("book_bible", {})
    cm = BOOK_CATALOG_META.get(bid, {})
    paras = doc["paragraphs"]
    total_chars = sum(len(p["original"]) for p in paras)

    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO books (
                id, title, author, year, profile, genre_label, tagline, epigraph,
                source_lang, license, cover_url, banner_url, accent_color, model_name,
                total_chapters, total_paragraphs, total_chars, avg_meaning, avg_readability, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, 1)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title, author=excluded.author, year=excluded.year,
                genre_label=excluded.genre_label, tagline=excluded.tagline,
                cover_url=excluded.cover_url, banner_url=excluded.banner_url,
                accent_color=excluded.accent_color, total_paragraphs=excluded.total_paragraphs,
                total_chars=excluded.total_chars, is_demo=1
            """,
            (
                bid,
                meta["title"],
                meta["author"],
                meta.get("year", ""),
                meta.get("profile", "fiction_ru"),
                cm.get("genre_label", "Фрагмент"),
                cm.get("tagline", ""),
                "",
                meta.get("source_lang", ""),
                meta.get("license", "Public Domain"),
                cm.get("cover_url", "/static/img/hero_alchemy.jpg"),
                cm.get("banner_url", "/static/img/hero_alchemy.jpg"),
                cm.get("accent_color", "#c98b4b"),
                "Эталон (мульти-агентный пайплайн)",
                len(paras),
                total_chars,
                ps.get("avg_scores", {}).get("meaning_fidelity", 9.0),
                ps.get("avg_scores", {}).get("readability", 9.0),
            ),
        )
        xray_entities = _clean_xray_entities(bid, bible.get("xray_entities", []))
        conn.execute(
            """
            INSERT INTO chapters (
                book_id, chapter_id, chapter_index, title, recap, voice_and_tone,
                style_guardrails_json, xray_json, stats_json, scene_url
            ) VALUES (?, 'ch01', 0, ?, ?, ?, ?, ?, ?, NULL)
            ON CONFLICT(book_id, chapter_id) DO UPDATE SET
                chapter_index=excluded.chapter_index,
                title=excluded.title,
                recap=excluded.recap,
                voice_and_tone=excluded.voice_and_tone,
                style_guardrails_json=excluded.style_guardrails_json,
                xray_json=excluded.xray_json,
                stats_json=excluded.stats_json,
                scene_url=excluded.scene_url
            """,
            (
                bid,
                meta.get("chapter_title", "Глава I"),
                bible.get("chapter_recap", ""),
                bible.get("voice_and_tone", ""),
                json.dumps(bible.get("style_guardrails", []), ensure_ascii=False),
                json.dumps(xray_entities, ensure_ascii=False),
                json.dumps({"paragraphs": len(paras), "chars": total_chars}, ensure_ascii=False),
            ),
        )

        valid_paras: list[str] = []
        for pi, p in enumerate(paras):
            st = p.get("styles", {})
            valid_paras.append(p["id"])
            conn.execute(
                """
                INSERT INTO paragraphs (
                    book_id, chapter_id, para_id, para_index, is_epigraph,
                    original, gentle, modern, patsan, corp, zoomer,
                    footnotes_json, xray_refs_json, critic_json, styles_critic_json
                ) VALUES (?, 'ch01', ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(book_id, para_id) DO UPDATE SET
                    chapter_id=excluded.chapter_id,
                    para_index=excluded.para_index,
                    is_epigraph=excluded.is_epigraph,
                    original=excluded.original,
                    gentle=excluded.gentle,
                    modern=excluded.modern,
                    patsan=excluded.patsan,
                    corp=excluded.corp,
                    zoomer=excluded.zoomer,
                    footnotes_json=excluded.footnotes_json,
                    xray_refs_json=excluded.xray_refs_json,
                    critic_json=excluded.critic_json,
                    styles_critic_json=excluded.styles_critic_json
                """,
                (
                    bid,
                    p["id"],
                    pi,
                    p["original"],
                    p["gentle"],
                    p["modern"],
                    st.get("patsan", p["modern"]),
                    st.get("corp", p["modern"]),
                    st.get("zoomer", p["modern"]),
                    json.dumps(p.get("footnotes", []), ensure_ascii=False),
                    json.dumps(p.get("xray_refs", []), ensure_ascii=False),
                    json.dumps(p.get("critic", {}), ensure_ascii=False),
                    json.dumps(p.get("styles_critic", {}), ensure_ascii=False),
                ),
            )

        _prune_removed_rows(conn, bid, ["ch01"], valid_paras)
    return bid


def sync_all():
    init_db()
    imported = []
    full_ids: set[str] = set()
    for name in [
        "queen_of_spades_full.json",
        "ridiculous_man_full.json",
        "art_of_war_full.json",
        "canterville_ghost_full.json",
        "lady_with_dog_full.json",
        "nos_full.json",
        "call_of_cthulhu_full.json",
        "ivan_ilyich_full.json",
        "metamorphosis_full.json",
        "jekyll_hyde_full.json",
        "war_and_peace_full.json",
    ]:
        p = OUT_GEMMA4 / name
        if p.exists():
            bid = import_full_book(p)
            full_ids.add(bid)
            imported.append(f"FULL:{bid}")
    for name in ["war_and_peace.json", "marcus_aurelius.json", "moby_dick.json"]:
        p = OUT_REF / name
        if p.exists():
            stem = p.stem
            if stem in full_ids:
                continue
            bid = import_demo_excerpt(p)
            imported.append(f"DEMO:{bid}")
    print(f"Synced {len(imported)} items into {DB_PATH}: {', '.join(imported)}")


if __name__ == "__main__":
    sync_all()
