"""Download and clean the complete Public Domain 'Война и мир' (Tolstoy, 1868-1869) from ilibrary.ru.
Preserves exact Volume -> Part -> Chapter hierarchy (361 chapters, Russian + original French),
strips editorial translation footnotes (<div class="fns">) and inline footnote markers (<fn>...</fn>),
and splits any paragraph longer than 1450 chars cleanly at sentence boundaries.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
import html as htmllib
import json
from pathlib import Path
import re
import time
import urllib.request

BASE_URL = "https://ilibrary.ru"
INDEX_URL = f"{BASE_URL}/text/11/index.html"
OUT_PATH = Path(__file__).resolve().parent.parent / "sources" / "war_and_peace_full.json"
RAW_CACHE_DIR = Path(__file__).resolve().parent.parent / "sources" / "wap_raw"

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}


def fetch_url(url: str, retries: int = 4) -> str:
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read().decode("windows-1251", errors="replace")
        except Exception as e:
            last_err = e
            time.sleep(0.8 * attempt)
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def parse_toc(index_html: str) -> list[dict]:
    # Extract all TOC entries in document order across l0 (Volume/Epilogue), l1 (Part), l2 (Chapter)
    pattern = re.compile(
        r'<div\s+class="?l([012])"?[^>]*>\s*<div\s+class="?d2"?[^>]*>\s*<p>\s*'
        r'<a\s+href="/text/11/p\.(\d+)/index\.html"[^>]*>(.*?)</a>',
        re.S | re.I,
    )
    rows = pattern.findall(index_html)
    if not rows:
        raise RuntimeError("No TOC rows matched!")

    vol_map = {
        "Том первый": ("v1", "Том I"),
        "Том второй": ("v2", "Том II"),
        "Том третий": ("v3", "Том III"),
        "Том четвертый": ("v4", "Том IV"),
        "Том четвёртый": ("v4", "Том IV"),
        "Эпилог": ("ep", "Эпилог"),
    }
    part_map = {
        "Часть первая": ("p1", "Часть 1"),
        "Часть вторая": ("p2", "Часть 2"),
        "Часть третья": ("p3", "Часть 3"),
        "Часть четвертая": ("p4", "Часть 4"),
        "Часть четвёртая": ("p4", "Часть 4"),
        "Часть пятая": ("p5", "Часть 5"),
    }

    cur_vol_code, cur_vol_lbl = "v1", "Том I"
    cur_part_code, cur_part_lbl = "p1", "Часть 1"
    chapters: list[dict] = []
    seen_pnums: set[int] = set()

    for lvl, pnum_s, raw_lbl in rows:
        pnum = int(pnum_s)
        lbl = re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", "", raw_lbl))).strip()
        if lvl == "0":
            cur_vol_code, cur_vol_lbl = vol_map.get(lbl, (f"v{pnum}", lbl))
            cur_part_code, cur_part_lbl = "p1", "Часть 1"
        elif lvl == "1":
            cur_part_code, cur_part_lbl = part_map.get(lbl, (f"p{pnum}", lbl))
        elif lvl == "2":
            if pnum in seen_pnums:
                continue
            seen_pnums.add(pnum)
            chapters.append({
                "pnum": pnum,
                "volume_code": cur_vol_code,
                "volume_title": cur_vol_lbl,
                "part_code": cur_part_code,
                "part_title": cur_part_lbl,
                "chapter_roman": lbl,
            })

    return chapters


def split_long_para(text: str, max_len: int = 1450) -> list[str]:
    if len(text) <= max_len:
        return [text]
    # Split cleanly at sentence boundaries (. ! ? … followed by space + capital/quote/dash)
    sents = re.split(r"(?<=[.!?…»\"])\s+(?=[A-ZА-ЯЁ«\"—–\-\(])", text)
    if len(sents) == 1:
        # Fallback: split near semicolons or commas
        sents = re.split(r"(?<=[;,])\s+", text)
    chunks: list[str] = []
    cur = ""
    for s in sents:
        s = s.strip()
        if not s:
            continue
        if cur and len(cur) + 1 + len(s) > max_len:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip() if cur else s
    if cur:
        chunks.append(cur)
    # Hard safety cap if a single huge sentence still exceeds max_len
    final: list[str] = []
    for c in chunks:
        while len(c) > max_len:
            cut = c.rfind(" ", 0, max_len)
            if cut < max_len // 2:
                cut = max_len
            final.append(c[:cut].strip())
            c = c[cut:].strip()
        if c:
            final.append(c)
    return final


def extract_chapter_paragraphs(page_html: str) -> list[str]:
    i_start = page_html.find('<div id="text"')
    if i_start == -1:
        raise RuntimeError("Missing <div id=\"text\">")
    # Stop strictly BEFORE editorial footnotes (<div class="fns">) or bottom nav (<div id="bnav">)
    cut_markers = ['<div class="fns"', '<div id="bnav"', '<div class="bnav"']
    i_end = len(page_html)
    for m in cut_markers:
        pos = page_html.find(m, i_start)
        if pos != -1 and pos < i_end:
            i_end = pos
    body = page_html[i_start:i_end]

    # Remove inline footnote markers (<fn>...</fn> and <sup>...</sup>)
    body = re.sub(r"<fn\b[^>]*>.*?</fn>", "", body, flags=re.S | re.I)
    body = re.sub(r"<sup\b[^>]*>.*?</sup>", "", body, flags=re.S | re.I)
    # Remove any embedded script/style blocks inside text
    body = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", "", body, flags=re.S | re.I)

    ztags = re.findall(r"<z\b[^>]*>(.*?)</z>", body, flags=re.S | re.I)
    paras: list[str] = []
    for raw_z in ztags:
        # Preserve intentional line breaks inside poems/letters as \n
        cleaned = re.sub(r"<br\s*/?>", "\n", raw_z, flags=re.I)
        cleaned = re.sub(r"<[^>]+>", "", cleaned)
        cleaned = htmllib.unescape(cleaned)
        # Normalize horizontal whitespace while preserving single newlines
        lines = [re.sub(r"[ \t\u00a0]+", " ", ln).strip() for ln in cleaned.replace("\r\n", "\n").split("\n")]
        txt = "\n".join(ln for ln in lines if ln).strip()
        # Clean stray space before punctuation left after removing <fn>1</fn>
        txt = re.sub(r"\s+([.,;:!?])", r"\1", txt)
        if not txt or txt in ("Конец", "Конец.", "* * *", "***", "Лев Толстой", "Л. Н. Толстой", "Война и мир"):
            continue
        paras.extend(split_long_para(txt, max_len=1450))
    return paras


def main():
    RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    print("Fetching TOC:", INDEX_URL)
    index_html = fetch_url(INDEX_URL)
    toc = parse_toc(index_html)
    print(f"Parsed {len(toc)} chapters from TOC.")
    assert len(toc) == 361, f"Expected 361 chapters, got {len(toc)}"

    def load_page(entry: dict) -> tuple[int, list[str]]:
        pnum = entry["pnum"]
        cache_file = RAW_CACHE_DIR / f"p{pnum:03d}.html"
        if cache_file.exists():
            raw = cache_file.read_text(encoding="utf-8")
        else:
            raw = fetch_url(f"{BASE_URL}/text/11/p.{pnum}/index.html")
            cache_file.write_text(raw, encoding="utf-8")
        paras = extract_chapter_paragraphs(raw)
        return pnum, paras

    t0 = time.time()
    page_paras: dict[int, list[str]] = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(load_page, e): e["pnum"] for e in toc}
        done = 0
        for fut in as_completed(futs):
            pnum, paras = fut.result()
            page_paras[pnum] = paras
            done += 1
            if done % 60 == 0 or done == len(toc):
                print(f"  Fetched {done}/{len(toc)} chapters ({time.time()-t0:.1f}s)", flush=True)

    chapters_out = []
    total_paras = 0
    total_chars = 0
    max_para_len = 0
    per_part_idx: dict[tuple[str, str], int] = {}

    for entry in toc:
        pnum = entry["pnum"]
        paras = page_paras[pnum]
        assert paras, f"Empty paragraphs for p.{pnum}"
        vp_key = (entry["volume_code"], entry["part_code"])
        per_part_idx[vp_key] = per_part_idx.get(vp_key, 0) + 1
        c_idx = per_part_idx[vp_key]

        cid = f"ch{pnum:03d}"
        ctitle = f"{entry['volume_title']} · {entry['part_title']} · Глава {entry['chapter_roman']}"
        p_objs = []
        for pi, txt in enumerate(paras, 1):
            p_objs.append({"id": f"{cid}_p{pi:02d}", "original": txt})
            total_paras += 1
            total_chars += len(txt)
            if len(txt) > max_para_len:
                max_para_len = len(txt)

        chapters_out.append({
            "chapter_id": cid,
            "chapter_title": ctitle,
            "volume": entry["volume_title"],
            "part": entry["part_title"],
            "chapter_roman": entry["chapter_roman"],
            "ilibrary_pnum": pnum,
            "paragraphs": p_objs,
        })

    doc = {
        "book_id": "war_and_peace",
        "profile": "fiction_ru",
        "title": "Война и мир",
        "author": "Л. Н. Толстой",
        "year": "1868–1869",
        "source_lang": "ru (с французскими вставками)",
        "license": "Public Domain (Россия, 1869)",
        "chapters": chapters_out,
    }
    OUT_PATH.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"\nSAVED {OUT_PATH} | chapters={len(chapters_out)} | paras={total_paras:,} | "
        f"chars={total_chars:,} | max_para={max_para_len} | size={OUT_PATH.stat().st_size/1024/1024:.2f} MB"
    )
    # Volume summary
    vol_stats: dict[str, list[int]] = {}
    for ch in chapters_out:
        st = vol_stats.setdefault(ch["volume"], [0, 0, 0])
        st[0] += 1
        st[1] += len(ch["paragraphs"])
        st[2] += sum(len(p["original"]) for p in ch["paragraphs"])
    for v, (nc, np, nch) in vol_stats.items():
        print(f"  {v:10s}: {nc:3d} ch | {np:5d} paras | {nch:9,d} chars")


if __name__ == "__main__":
    main()
