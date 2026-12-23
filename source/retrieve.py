"""
检索：结构化硬过滤 + FTS5 trigram + 子块回溯父块

关键约束：dynasty 必填。跨朝代的材料不在同一次检索里出现，
          这是「禁止跨朝代直接类比」在代码层的落地，不靠提示词。

索引里存的是简体化后的文本，所以繁体、简体输入都能命中；
但输出一律给 text_cite（繁体原样），不把简体当引用字形。

用法：
    python retrieve.py "化外人"
    python retrieve.py "諸化外人" --juan 卷第六
"""
import argparse
import re
import sqlite3
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "fashi.db"

_PUNCT = re.compile(
    r"[\s，。、；：！？「」『』（）()《》〈〉“”‘’\[\]【】—…·,.;:!?\"'<>/\\|《》〔〕]"
)

try:
    from opencc import OpenCC
    _t2s = OpenCC("t2s")
    def to_sim(s: str) -> str:
        return _t2s.convert(s)
except Exception:
    def to_sim(s: str) -> str:
        return s


def normalize(s: str) -> str:
    """去标点 + 繁转简，与入库时的 text_norm 口径一致。"""
    s = unicodedata.normalize("NFKC", s)
    return to_sim(_PUNCT.sub("", s))


def _ngrams(s: str, n: int = 3, cap: int = 12) -> list[str]:
    if len(s) < n:
        return [s] if s else []
    out, seen = [], set()
    for i in range(len(s) - n + 1):
        g = s[i:i + n]
        if g not in seen:
            seen.add(g)
            out.append(g)
    if len(out) > cap:
        step = len(out) / cap
        out = [out[int(i * step)] for i in range(cap)]
    return out


def search(q: str, dynasty: str, juan: str | None = None, k: int = 8) -> list[dict]:
    if not dynasty:
        raise ValueError("dynasty 必填：跨朝代检索被禁止")

    norm = normalize(q)
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row

    where, args = ["p.dynasty = ?"], [dynasty]
    if juan:
        where.append("p.juan = ?")
        args.append(juan)

    # trigram 的短语匹配要求连续子串，文言文里查询词与原文往往不连续
    # （「化外人相犯」对不上原文「諸化外人，同類自相犯者」），故切 3-gram 做 OR 召回
    if len(norm) >= 3:
        expr = " OR ".join(f'"{g}"' for g in _ngrams(norm))
        hits = conn.execute(
            f"""SELECT p.*, bm25(passage_fts) AS score
                FROM passage_fts f JOIN passage p ON p.rowid = f.rowid
                WHERE passage_fts MATCH ? AND {' AND '.join(where)}
                ORDER BY score LIMIT ?""",
            [expr, *args, k * 4]).fetchall()
    else:
        hits = conn.execute(
            f"""SELECT p.*, NULL AS score FROM passage p
                WHERE {' AND '.join(where)} AND p.text_norm LIKE ? LIMIT ?""",
            [*args, f"%{norm}%", k * 4]).fetchall()

    seen, out = set(), []
    for h in hits:
        root = h["parent_id"] or h["id"]
        if root in seen:
            continue
        seen.add(root)
        out.append(_fetch_tiao(conn, root))
        if len(out) >= k:
            break
    conn.close()
    return out


def _fetch_tiao(conn: sqlite3.Connection, root_id: str) -> dict:
    rows = conn.execute(
        "SELECT * FROM passage WHERE id = ? OR parent_id = ? ORDER BY seq",
        (root_id, root_id)).fetchall()
    h = rows[0]
    return {
        "work": h["work"], "juan": h["juan"], "pian": h["pian"],
        "tiao_no": h["tiao_no"], "collator": h["collator"],
        "edition": h["edition"], "page": h["page"],
        "glyph_status": h["glyph_status"], "verified": bool(h["verified"]),
        "segments": [{"layer": r["layer"], "text": r["text_cite"],
                      "page": r["page"]} for r in rows],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--dynasty", default="唐")
    ap.add_argument("--juan", default=None)
    a = ap.parse_args()

    res = search(a.query, a.dynasty, a.juan)
    if not res:
        print("未检索到材料。检索范围：本库现有卷次。")
        return 0
    for t in res:
        pg = f"第{t['page']}頁" if t["page"] else "頁碼待核"
        print(f"\n=== {t['work']} {t['juan']} 第{t['tiao_no']}條（{pg}） ===")
        for s in t["segments"]:
            print(f"  [{s['layer']}] {s['text']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
