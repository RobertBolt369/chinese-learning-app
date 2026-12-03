#!/usr/bin/env python3
"""
Fetch official HSK 1-4 (HSK 2.0) vocabulary from drkameleon/complete-hsk-vocabulary,
translate meanings to Vietnamese, and import into data/vocab.db.
"""

import json
import sqlite3
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "vocab.db"
CACHE_PATH = DATA_DIR / "hsk_1_4_vi.json"

SOURCE_URL = "https://raw.githubusercontent.com/drkameleon/complete-hsk-vocabulary/main/complete.json"

POS_MAP = {
    "n": "Danh từ",
    "v": "Động từ",
    "a": "Tính từ",
    "d": "Phó từ",
    "p": "Giới từ",
    "c": "Liên từ",
    "m": "Số từ",
    "q": "Lượng từ",
    "r": "Đại từ",
    "u": "Trợ từ",
    "e": "Thán từ",
    "o": "Tượng thanh",
    "f": "Phương vị từ",
    "t": "Thời gian từ",
    "s": "Nơi chốn",
    "b": "Từ phân biệt",
    "z": "Từ trạng thái",
    "i": "Thành ngữ",
    "l": "Quán dụng ngữ",
    "nz": "Danh từ riêng",
    "nr": "Tên người",
    "ns": "Địa danh",
    "nt": "Tổ chức",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def translate_batch(texts: list[str]) -> list[str]:
    """Translate a batch of short English strings to Vietnamese using Google Translate endpoint."""
    joined = "\n".join(t.replace("\n", " ").strip() for t in texts)
    params = urllib.parse.urlencode(
        {
            "client": "gtx",
            "sl": "en",
            "tl": "vi",
            "dt": "t",
            "q": joined,
        }
    )
    url = f"https://translate.googleapis.com/translate_a/single?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    translated = "".join(part[0] for part in raw[0] if part and part[0])
    lines = [line.strip() for line in translated.split("\n")]
    if len(lines) != len(texts):
        # Fallback: translate one by one if newline count drifted
        out = []
        for t in texts:
            p2 = urllib.parse.urlencode({"client": "gtx", "sl": "en", "tl": "vi", "dt": "t", "q": t})
            r2 = urllib.request.Request(f"https://translate.googleapis.com/translate_a/single?{p2}", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(r2, timeout=15) as resp2:
                d2 = json.loads(resp2.read().decode("utf-8"))
            out.append("".join(part[0] for part in d2[0] if part and part[0]).strip())
            time.sleep(0.05)
        return out
    return lines


def extract_hsk_1_4() -> list[dict]:
    print("Dang tai complete.json tu GitHub...")
    req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        all_words = json.loads(resp.read().decode("utf-8"))

    target_levels = ("old-1", "old-2", "old-3", "old-4")
    items = []

    for entry in all_words:
        levels = entry.get("level", [])
        matched = None
        for lv in target_levels:
            if lv in levels:
                matched = lv
                break
        if not matched:
            continue

        hsk_num = matched.split("-")[1]
        tag = f"HSK {hsk_num}"
        hanzi = entry.get("simplified", "").strip()
        forms = entry.get("forms", [])
        if not hanzi or not forms:
            continue

        form0 = forms[0]
        pinyin = form0.get("transcriptions", {}).get("pinyin", "").strip()
        meanings_en = form0.get("meanings", [])
        # Keep top 3 concise meanings
        meaning_en = "; ".join(m.strip() for m in meanings_en[:3] if m.strip())
        if not pinyin or not meaning_en:
            continue

        pos_list = entry.get("pos", [])
        pos_vi = ", ".join(POS_MAP.get(p, p) for p in pos_list[:2]) if pos_list else ""

        items.append(
            {
                "hanzi": hanzi,
                "pinyin": pinyin,
                "meaning_en": meaning_en,
                "tag": tag,
                "note": pos_vi,
            }
        )

    # Sort by HSK 1 -> HSK 4, then pinyin
    items.sort(key=lambda x: (x["tag"], x["pinyin"].lower()))
    print(f"Da trich xuat {len(items)} tu HSK 1-4.")
    return items


def build_vietnamese_dataset() -> list[dict]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if CACHE_PATH.exists():
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            cached = json.load(f)
        if len(cached) >= 1100 and all(item.get("meaning") for item in cached):
            print(f"Su dung cache co san ({len(cached)} tu).")
            return cached

    items = extract_hsk_1_4()
    batch_size = 30
    total = len(items)
    for start in range(0, total, batch_size):
        batch = items[start : start + batch_size]
        en_texts = [b["meaning_en"] for b in batch]
        vi_texts = translate_batch(en_texts)
        for b, vi in zip(batch, vi_texts):
            b["meaning"] = vi
        print(f"Da dich {min(start + batch_size, total)}/{total} tu...")
        time.sleep(0.15)

    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    return items


def import_to_db(items: list[dict]) -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Khong tim thay {DB_PATH}. Hay chay server.py it nhat 1 lan.")

    now = utc_now()
    inserted = 0
    updated = 0

    with sqlite3.connect(DB_PATH) as conn:
        # Remove old seed tags like HSK1 if exact hanzi is in HSK 1-4 to avoid duplicates
        existing_rows = conn.execute("SELECT id, hanzi, tag FROM vocab").fetchall()
        existing_by_hanzi = {row[1]: (row[0], row[2]) for row in existing_rows}

        for item in items:
            hanzi = item["hanzi"]
            pinyin = item["pinyin"]
            meaning = item["meaning"]
            tag = item["tag"]
            note = item.get("note", "")

            if hanzi in existing_by_hanzi:
                row_id, old_tag = existing_by_hanzi[hanzi]
                # Update tag to standardized "HSK 1".."HSK 4" if it was empty or old seed "HSK1"
                if old_tag in ("", "HSK1", "HSK2", "HSK3", "HSK4"):
                    conn.execute(
                        "UPDATE vocab SET tag = ?, pinyin = ?, meaning = ?, note = COALESCE(NULLIF(note, ''), ?), updated_at = ? WHERE id = ?",
                        (tag, pinyin, meaning, note, now, row_id),
                    )
                    updated += 1
            else:
                conn.execute(
                    """
                    INSERT INTO vocab (hanzi, pinyin, meaning, example, note, tag, created_at, updated_at)
                    VALUES (?, ?, ?, '', ?, ?, ?, ?)
                    """,
                    (hanzi, pinyin, meaning, note, tag, now, now),
                )
                inserted += 1

        conn.commit()

        counts = conn.execute(
            "SELECT tag, COUNT(*) FROM vocab GROUP BY tag ORDER BY tag"
        ).fetchall()

    print(f"Hoan tat! Them moi: {inserted}, Cap nhat: {updated}")
    print("Thong ke theo danh muc:")
    for tag, cnt in counts:
        print(f"  - {tag or '(Khong danh muc)'}: {cnt} tu")


if __name__ == "__main__":
    dataset = build_vietnamese_dataset()
    import_to_db(dataset)
