"""
Full-Book Multi-Chapter Book-Adapt Pipeline for Colab (Gemma-4-31B-it / llama-server).
Features:
- Rolling chapter-by-chapter Book Bible & STRICTLY spoiler-free X-Ray snapshots per chapter
- Smart character-budget chunking (~2200 chars, max 10 paragraphs) so short dialogues and dense prose balance evenly
- Concurrent chunk execution (--workers 3) utilizing llama-server continuous batching (--parallel 3)
- Full 6 stages: Book Bible -> Gentle+Modern+Footnotes -> Literary Critic -> Fun Styles (patsan/corp/zoomer) -> Style Critic
- Automatic checkpoint resume per chapter AND per stage!
"""
import argparse
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from openai import OpenAI


def extract_json(raw: str) -> dict:
    s = (raw or "").strip()
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.S).strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", s, flags=re.S)
    if m:
        s = m.group(1)
    else:
        first = s.find("{")
        last = s.rfind("}")
        if first != -1 and last != -1 and last > first:
            s = s[first : last + 1]
    s = re.sub(r",\s*([}\]])", r"\1", s)
    return json.loads(s)


def make_chunks(paragraphs: list[dict], max_chars: int = 2100, max_paras: int = 10) -> list[list[dict]]:
    chunks, cur, cur_chars = [], [], 0
    for p in paragraphs:
        plen = len(p["original"])
        if cur and (cur_chars + plen > max_chars or len(cur) >= max_paras):
            chunks.append(cur)
            cur, cur_chars = [], 0
        cur.append(p)
        cur_chars += plen
    if cur:
        chunks.append(cur)
    return chunks


class FullBookRunner:
    def __init__(self, base_url: str, model: str, prompts_dir: Path, workers: int = 3, smart_s6: bool = False):
        self.base_url = base_url
        self.model = model
        self.prompts_dir = prompts_dir
        self.workers = workers
        self.smart_s6 = smart_s6
        self._lock = threading.Lock()
        self.stats = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "wall_s": 0.0}

    def load_prompt(self, name: str) -> str:
        return (self.prompts_dir / name).read_text(encoding="utf-8")

    def call_json(self, tag: str, system_prompt: str, user_payload: str, *, temperature: float = 0.7, max_tokens: int = 8192, validator=None, retries: int = 5) -> dict:
        client = OpenAI(base_url=self.base_url, api_key=os.environ.get("LLM_API_KEY", "EMPTY"))
        base_messages = [
            {"role": "system", "content": system_prompt + "\n\nCRITICAL: Output ONLY strictly valid UTF-8 JSON (double quotes, escape any inner quotes as \\\", no trailing commas, no markdown or commentary outside JSON)."},
            {"role": "user", "content": user_payload},
        ]
        messages = list(base_messages)
        last_err = None
        for attempt in range(1, retries + 1):
            t0 = time.time()
            cur_temp = temperature if attempt == 1 else min(0.95, temperature + 0.08 * (attempt - 1))
            extra = {"chat_template_kwargs": {"enable_thinking": False}}
            if attempt >= 2:
                extra["repeat_penalty"] = min(1.22, 1.04 + 0.04 * (attempt - 1))
            resp = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=cur_temp,
                top_p=0.95,
                max_tokens=max_tokens,
                extra_body=extra,
            )
            dt = time.time() - t0
            u = resp.usage
            pt = u.prompt_tokens if u else 0
            ct = u.completion_tokens if u else 0
            finish_reason = getattr(resp.choices[0], "finish_reason", None)
            with self._lock:
                self.stats["calls"] += 1
                self.stats["prompt_tokens"] += pt
                self.stats["completion_tokens"] += ct
            content = resp.choices[0].message.content or ""
            print(f"    [{tag} try {attempt}] {dt:.1f}s | in={pt} out={ct} ({ct/max(dt,0.01):.1f} tok/s)", flush=True)
            try:
                data = extract_json(content)
                if validator:
                    validator(data)
                return data
            except Exception as e:
                last_err = e
                print(f"    !! Retry {tag} try {attempt}: {e}", flush=True)
                hit_limit = (finish_reason == "length") or (ct >= max_tokens - 64)
                if hit_limit or attempt >= 2:
                    # Never feed back a truncated/looping generation; retry cleanly with anti-loop penalty
                    messages = [
                        base_messages[0],
                        {"role": "user", "content": user_payload + f"\n\n[RETRY NOTE: Previous attempt failed ({e}). Output concise, strictly valid JSON with no repetition and properly escaped quotes.]"},
                    ]
                else:
                    messages = list(base_messages) + [
                        {"role": "assistant", "content": content[:2500]},
                        {"role": "user", "content": f"Validation error: {e}. Return ONLY corrected strictly valid JSON with ALL required keys and exact paragraph IDs."},
                    ]
        raise RuntimeError(f"Failed {tag}: {last_err}")

    def process_chapter(self, book_meta: dict, chapter: dict, prev_bible: dict | None, work_dir: Path) -> tuple[dict, dict]:
        cid = chapter["chapter_id"]
        paras = chapter["paragraphs"]
        ch_done = work_dir / f"{cid}_DONE.json"
        if ch_done.exists():
            saved = json.loads(ch_done.read_text(encoding="utf-8"))
            print(f"\n=== {cid} ({chapter['chapter_title']}) LOADED FROM CHECKPOINT ===", flush=True)
            return saved, saved["chapter_bible"]

        t_ch = time.time()
        chunks = make_chunks(paras)
        print(f"\n=== {cid} ({chapter['chapter_title']}): {len(paras)} paras, {sum(len(p['original']) for p in paras)} chars, {len(chunks)} chunks ===", flush=True)
        ch_meta = {**book_meta, "chapter_id": cid, "chapter_title": chapter["chapter_title"]}

        # --- Stage 1: Rolling Spoiler-Free Chapter Bible ---
        s1_path = work_dir / f"{cid}_s1_bible.json"
        if s1_path.exists():
            bible = json.loads(s1_path.read_text(encoding="utf-8"))
        else:
            s1_sys = self.load_prompt("01_book_bible.md")
            prev_note = (
                "You are continuing a book. Update/merge the previous_book_bible with new characters, terms, and events from THIS chapter ONLY. "
                "Keep existing entity IDs stable! Do NOT spoil any future chapters!"
                if prev_bible
                else "This is Chapter 1. Build the initial book_bible strictly from this chapter ONLY (zero spoilers for later chapters!)."
            )
            s1_user = (
                f"{prev_note}\nReturn JSON with exact keys: voice_and_tone (str), style_guardrails (list[str]), "
                "forbidden_slop (list[str]), chapter_recap (str), xray_entities (list of {id, name, type, aliases, summary_no_spoilers, first_seen}). "
                "Keep xray_entities concise: at most 20 most important entities across the book, each summary_no_spoilers 1-2 crisp sentences.\n\n"
                + json.dumps({"book_meta": ch_meta, "previous_book_bible": prev_bible, "paragraphs": paras}, ensure_ascii=False)
            )
            def val_bible(d):
                for k in ["voice_and_tone", "style_guardrails", "forbidden_slop", "chapter_recap", "xray_entities"]:
                    assert k in d, f"missing {k}"
                assert isinstance(d["xray_entities"], list) and len(d["xray_entities"]) >= 1
                for e in d["xray_entities"]:
                    for ek in ["id", "name", "type", "aliases", "summary_no_spoilers", "first_seen"]:
                        assert ek in e, f"entity missing {ek}"
            bible = self.call_json(f"{cid}:s1_bible", s1_sys, s1_user, temperature=0.45, max_tokens=3600, validator=val_bible)
            s1_path.write_text(json.dumps(bible, ensure_ascii=False, indent=2), encoding="utf-8")

        valid_eids = {e["id"] for e in bible["xray_entities"]}

        # --- Stage 2: Gentle + Modern + Footnotes (parallel chunks!) ---
        s2_path = work_dir / f"{cid}_s2_draft.json"
        if s2_path.exists():
            draft_paras = json.loads(s2_path.read_text(encoding="utf-8"))
        else:
            s2_sys = self.load_prompt("02_adapt_chunk.md")
            def run_s2_chunk(ci_chunk):
                ci, chunk = ci_chunk
                exp_ids = [p["id"] for p in chunk]
                prev_ctx = chunks[ci - 1][-2:] if ci > 0 else []
                prof = book_meta.get("profile", "fiction_ru")
                if prof == "foreign_to_ru":
                    lang_rule = "Translate directly from the English original into vivid, idiomatic Russian in BOTH gentle (literary translation preserving metaphors/rhythm) and modern (crisp, effortless modern Russian)! Preserve any numbered aphorism markers (1., 2., ...) if present."
                elif prof == "philosophy":
                    lang_rule = "Preserve philosophical/strategic precision in BOTH gentle and modern while making the Russian crystal clear!"
                else:
                    lang_rule = (
                        "MANDATORY: Translate EVERY French/foreign sentence, phrase, and greeting into natural, idiomatic Russian "
                        "in BOTH gentle AND modern — NEVER leave French sentences untranslated in gentle or modern "
                        "(the original field already preserves the French!)."
                    )
                s2_user = (
                    "Return JSON: {\"paragraphs\": [{\"id\": ..., \"gentle\": ..., \"modern\": ..., "
                    "\"footnotes\": [{\"anchor\": ..., \"title\": ..., \"note\": ..., \"kind\": \"history|language|allusion|philosophy|realia\"}], "
                    "\"xray_refs\": [...]}]}.\n"
                    f"Output ALL {len(exp_ids)} paragraphs with exact IDs {exp_ids}. "
                    f"Use ONLY xray_refs from {sorted(valid_eids)}. {lang_rule} "
                    "Every footnote anchor MUST appear verbatim in gentle or modern.\n\n"
                    + json.dumps({"book_meta": ch_meta, "book_bible": bible, "previous_context": prev_ctx, "paragraphs": chunk}, ensure_ascii=False)
                )
                def val_s2(d):
                    assert "paragraphs" in d and [x["id"] for x in d["paragraphs"]] == exp_ids, f"IDs mismatch expected {exp_ids}"
                    for x in d["paragraphs"]:
                        assert x.get("gentle") and x.get("modern"), f"empty gentle/modern in {x['id']}"
                res = self.call_json(f"{cid}:s2_c{ci+1}", s2_sys, s2_user, temperature=0.65, max_tokens=8192, validator=val_s2)
                out_list = []
                for src_p, item in zip(chunk, res["paragraphs"]):
                    fns = []
                    for fn in item.get("footnotes", []):
                        if isinstance(fn, dict) and fn.get("anchor") and fn.get("note"):
                            if fn["anchor"] in item["gentle"] or fn["anchor"] in item["modern"]:
                                fns.append({
                                    "anchor": fn["anchor"],
                                    "title": fn.get("title") or fn["anchor"],
                                    "note": fn["note"],
                                    "kind": fn.get("kind") if fn.get("kind") in {"history", "language", "allusion", "philosophy", "realia"} else "realia",
                                })
                    out_list.append({
                        "id": src_p["id"],
                        "original": src_p["original"],
                        "gentle_draft": item["gentle"],
                        "modern_draft": item["modern"],
                        "footnotes": fns,
                        "xray_refs": [r for r in item.get("xray_refs", []) if r in valid_eids],
                    })
                return out_list

            with ThreadPoolExecutor(max_workers=self.workers) as ex:
                chunk_results = list(ex.map(run_s2_chunk, enumerate(chunks)))
            draft_paras = [p for sub in chunk_results for p in sub]
            s2_path.write_text(json.dumps(draft_paras, ensure_ascii=False, indent=2), encoding="utf-8")

        # --- Stage 3+4: Independent Literary Critic (parallel chunks!) ---
        s3_path = work_dir / f"{cid}_s3_critic.json"
        if s3_path.exists():
            final_paras = json.loads(s3_path.read_text(encoding="utf-8"))
        else:
            s3_sys = self.load_prompt("03_critic_audit.md")
            draft_chunks = []
            offset = 0
            for ch in chunks:
                draft_chunks.append(draft_paras[offset : offset + len(ch)])
                offset += len(ch)

            def run_s3_chunk(ci_chunk):
                ci, chunk = ci_chunk
                exp_ids = [p["id"] for p in chunk]
                s3_user = (
                    "Return JSON: {\"paragraphs\": [{\"id\": ..., "
                    "\"critic\": {\"scores\": {\"meaning_fidelity\": int, \"style_preservation\": int, \"readability\": int, \"anti_slop\": int}, "
                    "\"verdict\": \"pass|revised\", \"issues\": [str], \"changes_made\": str}, "
                    "\"gentle\": \"... (OMIT if verdict=='pass' or unchanged)\", \"modern\": \"... (OMIT if verdict=='pass' or unchanged)\"}]}.\n"
                    f"Output ALL {len(exp_ids)} paragraphs with exact IDs {exp_ids}. "
                    "CRITICAL SPEED & QUALITY RULE: Only set verdict='revised' and output gentle/modern when there is a real meaning error, "
                    "untranslated French phrase, awkward grammar, or real slop (typically 15-30% of paragraphs). "
                    "If a paragraph is already strong and fully in Russian, set verdict='pass' and OMIT 'gentle' and 'modern' keys! "
                    "Write ALL issues and changes_made STRICTLY in Russian.\n\n"
                    + json.dumps({"book_meta": ch_meta, "book_bible": bible, "paragraphs": chunk}, ensure_ascii=False)
                )
                def val_s3(d):
                    assert "paragraphs" in d and [x["id"] for x in d["paragraphs"]] == exp_ids, f"IDs mismatch expected {exp_ids}"
                    for x in d["paragraphs"]:
                        sc = x.get("critic", {}).get("scores", {})
                        for k in ["meaning_fidelity", "style_preservation", "readability", "anti_slop"]:
                            assert isinstance(sc.get(k), (int, float)), f"bad score {k}"
                res = self.call_json(f"{cid}:s3_c{ci+1}", s3_sys, s3_user, temperature=0.4, max_tokens=8192, validator=val_s3)
                out_list = []
                for dp, item in zip(chunk, res["paragraphs"]):
                    c = item["critic"]
                    new_g = (item.get("gentle") or "").strip() or dp["gentle_draft"]
                    new_m = (item.get("modern") or "").strip() or dp["modern_draft"]
                    verdict = "revised" if (new_g != dp["gentle_draft"] or new_m != dp["modern_draft"] or c.get("verdict") == "revised") else "pass"
                    out_list.append({
                        **dp,
                        "gentle": new_g,
                        "modern": new_m,
                        "critic": {
                            "scores": {k: int(round(c["scores"][k])) for k in ["meaning_fidelity", "style_preservation", "readability", "anti_slop"]},
                            "verdict": verdict,
                            "issues": c.get("issues", []),
                            "changes_made": c.get("changes_made", ""),
                        },
                    })
                return out_list

            with ThreadPoolExecutor(max_workers=self.workers) as ex:
                chunk_results = list(ex.map(run_s3_chunk, enumerate(draft_chunks)))
            final_paras = [p for sub in chunk_results for p in sub]
            s3_path.write_text(json.dumps(final_paras, ensure_ascii=False, indent=2), encoding="utf-8")

        # --- Stage 5: Fun Styles (patsan, corp, zoomer) (parallel chunks!) ---
        s5_path = work_dir / f"{cid}_s5_styles.json"
        if s5_path.exists():
            styles_draft_map = json.loads(s5_path.read_text(encoding="utf-8"))
        else:
            s5_sys = self.load_prompt("05_fun_styles.md")
            final_chunks = []
            offset = 0
            for ch in chunks:
                final_chunks.append(final_paras[offset : offset + len(ch)])
                offset += len(ch)

            def run_s5_chunk(ci_chunk):
                ci, chunk = ci_chunk
                exp_ids = [p["id"] for p in chunk]
                slim = [{"id": p["id"], "original": p["original"], "gentle": p["gentle"], "modern": p["modern"]} for p in chunk]
                s5_user = (
                    "Return JSON: {\"paragraphs\": [{\"id\": ..., \"styles_draft\": {\"patsan\": ..., \"corp\": ..., \"zoomer\": ...}}]}.\n"
                    f"Output ALL {len(exp_ids)} paragraphs with exact IDs {exp_ids}. Keep 100% of plot facts, character names, arguments, and author irony! "
                    "MANDATORY: NEVER leave French/foreign sentences untranslated — adapt ALL speech 100% into vivid Russian (use gentle/modern as semantic reference). "
                    "Organic Russian 18+ profanity allowed as sharp punchlines in patsan (and sparingly in zoomer), ZERO profanity in corp!\n\n"
                    + json.dumps({"book_meta": ch_meta, "paragraphs": slim}, ensure_ascii=False)
                )
                def val_s5(d):
                    assert "paragraphs" in d and [x["id"] for x in d["paragraphs"]] == exp_ids, f"IDs mismatch expected {exp_ids}"
                    for x in d["paragraphs"]:
                        st = x.get("styles_draft") or x.get("styles")
                        assert isinstance(st, dict) and all(isinstance(st.get(k), str) and st[k].strip() for k in ["patsan", "corp", "zoomer"])
                res = self.call_json(f"{cid}:s5_c{ci+1}", s5_sys, s5_user, temperature=0.85, max_tokens=8192, validator=val_s5)
                return {item["id"]: (item.get("styles_draft") or item.get("styles")) for item in res["paragraphs"]}

            with ThreadPoolExecutor(max_workers=self.workers) as ex:
                parts = list(ex.map(run_s5_chunk, enumerate(final_chunks)))
            styles_draft_map = {}
            for d in parts:
                styles_draft_map.update(d)
            s5_path.write_text(json.dumps(styles_draft_map, ensure_ascii=False, indent=2), encoding="utf-8")

        # --- Stage 6: Fun Styles Critic (parallel chunks!) ---
        s6_path = work_dir / f"{cid}_s6_styles_final.json"
        if s6_path.exists():
            styles_final_map = json.loads(s6_path.read_text(encoding="utf-8"))
        else:
            s6_sys = self.load_prompt("06_fun_styles_critic.md")
            final_chunks = []
            offset = 0
            for ch in chunks:
                final_chunks.append(final_paras[offset : offset + len(ch)])
                offset += len(ch)

            def chunk_needs_s6(chunk) -> bool:
                if not self.smart_s6:
                    return True
                profanity_re = re.compile(r"\b(?:ху[йяеёи]|пизд|бля[дт]?|еб[ауёио]|ёб|сук[аиу]|хер[а-я]*|жоп[а-я]*|муд[ао]|дерьм|нахуй|нахер|заеб|охуе)", re.I)
                french_run_re = re.compile(r"(?:[A-Za-zÀ-ÿ']{2,}\s+){3,}[A-Za-zÀ-ÿ']{2,}")
                for p in chunk:
                    st = styles_draft_map[p["id"]]
                    # 1. Zero profanity in corp
                    if profanity_re.search(st.get("corp", "")):
                        return True
                    # 2. Catch untranslated multi-word French sentences in patsan / zoomer (and long French in corp)
                    for k in ("patsan", "zoomer"):
                        if french_run_re.search(st.get(k, "")):
                            return True
                    if re.search(r"(?:[A-Za-zÀ-ÿ']{2,}\s+){5,}[A-Za-zÀ-ÿ']{2,}", st.get("corp", "")):
                        return True
                    # 3. Catch truncated/lazy adaptation
                    mlen = len(p.get("modern", ""))
                    if mlen > 70:
                        for k in ("patsan", "corp", "zoomer"):
                            if len(st.get(k, "")) < mlen * 0.42:
                                return True
                return False

            def run_s6_chunk(ci_chunk):
                ci, chunk = ci_chunk
                if not chunk_needs_s6(chunk):
                    return {
                        p["id"]: {
                            "id": p["id"],
                            "styles_critic": {"verdict": "pass", "issues": [], "changes_made": ""},
                            "styles": {k: styles_draft_map[p["id"]][k] for k in ["patsan", "corp", "zoomer"]},
                        }
                        for p in chunk
                    }
                exp_ids = [p["id"] for p in chunk]
                audit = [{"id": p["id"], "original": p["original"], "gentle": p["gentle"], "modern": p["modern"], "styles_draft": styles_draft_map[p["id"]]} for p in chunk]
                s6_user = (
                    "Return JSON: {\"paragraphs\": [{\"id\": ..., "
                    "\"styles_critic\": {\"verdict\": \"pass|revised\", \"issues\": [str], \"changes_made\": str}, "
                    "\"styles\": {\"patsan\": \"(ONLY if changed)\", \"corp\": \"(ONLY if changed)\", \"zoomer\": \"(ONLY if changed)\"}}]}\n"
                    f"Output ALL {len(exp_ids)} paragraphs with exact IDs {exp_ids}. "
                    "CRITICAL SPEED & QUALITY RULE: Only revise a style key if there is flat tone, censorship, untranslated French, profanity in corp, or factual distortion (typically 15-30% of paragraphs). "
                    "If already vivid and accurate, set verdict='pass' and OMIT 'styles' (or set {}). If revised, include ONLY the style keys you actually improved! "
                    "Write ALL issues and changes_made STRICTLY in Russian. Keep ZERO profanity in corp!\n\n"
                    + json.dumps({"book_meta": ch_meta, "paragraphs": audit}, ensure_ascii=False)
                )
                def val_s6(d):
                    assert "paragraphs" in d and [x["id"] for x in d["paragraphs"]] == exp_ids, f"IDs mismatch expected {exp_ids}"
                    for x in d["paragraphs"]:
                        assert isinstance(x.get("styles_critic"), dict)
                        if "styles" in x and x["styles"] is not None:
                            assert isinstance(x["styles"], dict)
                res = self.call_json(f"{cid}:s6_c{ci+1}", s6_sys, s6_user, temperature=0.5, max_tokens=8192, validator=val_s6)
                merged = {}
                for item in res["paragraphs"]:
                    pid = item["id"]
                    draft = styles_draft_map[pid]
                    patch = item.get("styles") or {}
                    merged[pid] = {
                        "id": pid,
                        "styles_critic": item["styles_critic"],
                        "styles": {k: ((patch.get(k) or "").strip() or draft[k]) for k in ["patsan", "corp", "zoomer"]},
                    }
                return merged

            with ThreadPoolExecutor(max_workers=self.workers) as ex:
                parts = list(ex.map(run_s6_chunk, enumerate(final_chunks)))
            styles_final_map = {}
            for d in parts:
                styles_final_map.update(d)
            s6_path.write_text(json.dumps(styles_final_map, ensure_ascii=False, indent=2), encoding="utf-8")

        # Merge chapter output
        srev = 0
        for p in final_paras:
            pid = p["id"]
            dst = styles_draft_map[pid]
            fin = styles_final_map[pid]
            fst = fin["styles"]
            sc = fin["styles_critic"]
            changed = any(dst[k] != fst[k] for k in ["patsan", "corp", "zoomer"])
            verdict = "revised" if (changed or sc.get("verdict") == "revised") else "pass"
            if verdict == "revised":
                srev += 1
            p["styles_draft"] = dst
            p["styles"] = fst
            p["styles_critic"] = {
                "verdict": verdict,
                "issues": sc.get("issues", []),
                "changes_made": sc.get("changes_made", ""),
            }

        n = len(final_paras)
        ch_out = {
            "chapter_id": cid,
            "chapter_title": chapter["chapter_title"],
            "chapter_bible": bible,
            "paragraphs": final_paras,
            "chapter_stats": {
                "paragraphs": n,
                "chars": sum(len(p["original"]) for p in final_paras),
                "literary_revised": sum(1 for p in final_paras if p["critic"]["verdict"] == "revised"),
                "styles_revised": srev,
                "avg_scores": {
                    k: round(sum(p["critic"]["scores"][k] for p in final_paras) / n, 1)
                    for k in ["meaning_fidelity", "style_preservation", "readability", "anti_slop"]
                },
                "elapsed_s": round(time.time() - t_ch, 1),
            },
        }
        ch_done.write_text(json.dumps(ch_out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"=== {cid} DONE in {ch_out['chapter_stats']['elapsed_s']}s | lit_rev={ch_out['chapter_stats']['literary_revised']}/{n} style_rev={srev}/{n} ===", flush=True)
        return ch_out, bible


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--work-dir", type=Path, required=True)
    ap.add_argument("--prompts-dir", type=Path, required=True)
    ap.add_argument("--base-url", default="http://127.0.0.1:8081/v1")
    ap.add_argument("--model", default="gemma-4-31B-it-UD-Q6_K_XL")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--chapters", nargs="*", help="Optional subset of chapter_ids to run (e.g. ch01 ch02)")
    ap.add_argument("--start-idx", type=int, default=1, help="1-indexed inclusive start chapter for sharded runs")
    ap.add_argument("--end-idx", type=int, default=0, help="1-indexed inclusive end chapter (0 = end of book)")
    ap.add_argument("--seed-bible", type=Path, default=None, help="Optional initial spoiler-free bible JSON for shard start")
    ap.add_argument("--skip-assemble", action="store_true", help="Do not write --out JSON (for parallel shards)")
    ap.add_argument("--continue-on-error", action="store_true", help="Log chapter errors and keep processing remaining chapters")
    ap.add_argument("--smart-s6", action="store_true", help="Run LLM Stage 6 style critic only on chunks flagged by automated quality gates (profanity-in-corp, untranslated French, truncation)")
    args = ap.parse_args()

    src = json.loads(args.source.read_text(encoding="utf-8"))
    book_meta = {k: v for k, v in src.items() if k != "chapters"}
    args.work_dir.mkdir(parents=True, exist_ok=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)

    runner = FullBookRunner(args.base_url, args.model, args.prompts_dir, workers=args.workers, smart_s6=args.smart_s6)
    t0 = time.time()

    prev_bible = json.loads(args.seed_bible.read_text(encoding="utf-8")) if (args.seed_bible and args.seed_bible.exists()) else None
    out_chapters = []
    target_set = set(args.chapters) if args.chapters else None
    total_chs = len(src["chapters"])
    start_i = max(1, args.start_idx)
    end_i = args.end_idx if args.end_idx > 0 else total_chs

    errors = []
    for idx1, ch in enumerate(src["chapters"], 1):
        cid = ch["chapter_id"]
        done_p = args.work_dir / f"{cid}_DONE.json"
        if idx1 < start_i or idx1 > end_i:
            continue
        if target_set and cid not in target_set:
            if done_p.exists():
                saved = json.loads(done_p.read_text(encoding="utf-8"))
                out_chapters.append(saved)
                prev_bible = saved["chapter_bible"]
            continue
        try:
            ch_out, prev_bible = runner.process_chapter(book_meta, ch, prev_bible, args.work_dir)
            out_chapters.append(ch_out)
        except Exception as e:
            print(f"!! CHAPTER ERROR {cid}: {e}", flush=True)
            errors.append((cid, str(e)))
            if not args.continue_on_error:
                raise

    runner.stats["wall_s"] = round(time.time() - t0, 1)
    agg_tps = runner.stats["completion_tokens"] / max(runner.stats["wall_s"], 0.01)
    if args.skip_assemble:
        print(f"\nSHARD [{start_i}..{end_i}] DONE: {len(out_chapters)} ch, errors={len(errors)}, wall={runner.stats['wall_s']}s, agg={agg_tps:.1f} tok/s", flush=True)
        return

    # Assemble full book JSON from all completed chapters on disk
    all_done = []
    for ch in src["chapters"]:
        done_p = args.work_dir / f"{ch['chapter_id']}_DONE.json"
        if done_p.exists():
            all_done.append(json.loads(done_p.read_text(encoding="utf-8")))

    total_paras = sum(c["chapter_stats"]["paragraphs"] for c in all_done)
    total_chars = sum(c["chapter_stats"]["chars"] for c in all_done)
    all_p = [p for c in all_done for p in c["paragraphs"]]
    full_doc = {
        "book_meta": book_meta,
        "chapters": all_done,
        "book_summary": {
            "completed_chapters": len(all_done),
            "total_chapters": len(src["chapters"]),
            "total_paragraphs": total_paras,
            "total_chars": total_chars,
            "literary_revised": sum(1 for p in all_p if p["critic"]["verdict"] == "revised"),
            "styles_revised": sum(1 for p in all_p if p["styles_critic"]["verdict"] == "revised"),
            "avg_scores": {
                k: round(sum(p["critic"]["scores"][k] for p in all_p) / max(len(all_p), 1), 1)
                for k in ["meaning_fidelity", "style_preservation", "readability", "anti_slop"]
            },
            "model": args.model,
            "last_run_stats": runner.stats,
        },
    }
    args.out.write_text(json.dumps(full_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nFULL BOOK SAVED -> {args.out} ({len(all_done)}/{len(src['chapters'])} ch, {total_paras} paras, wall={runner.stats['wall_s']}s, agg={agg_tps:.1f} tok/s)", flush=True)


if __name__ == "__main__":
    main()
