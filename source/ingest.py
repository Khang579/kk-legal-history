"""
入库脚本：data/raw/*.json -> fashi.db

JSON 由 parse_guoxue.py 抓取解析生成（繁体底本，条次内嵌）。
其结构为「一卷一文件、内含多条」，本脚本负责把条内段落铺平入库、
按条建立父子关系、并写入校勘记与条数校验结果。

用法：
    python ingest.py
"""
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "fashi.db"
RAW = ROOT / "data" / "raw"

_PUNCT = re.compile(
    r"[\s，。、；：！？「」『』（）()《》〈〉“”‘’\[\]【】—…·,.;:!?\"'<>/\\|《》〔〕]"
)

# 繁简桥：让简体查询能命中繁体正文（未装 opencc 时退化为恒等并告警）
try:
    from opencc import OpenCC
    _cc = OpenCC("t2s")
    def to_sim(s: str) -> str:
        return _cc.convert(s)
    HAS_OPENCC = True
except Exception:
    def to_sim(s: str) -> str:
        return s
    HAS_OPENCC = False


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    return _PUNCT.sub("", s)


def classify(text: str) -> str:
    for p in ("【疏】", "【疏議】", "疏議曰", "䟽議曰"):
        if text.startswith(p):
            return "疏议"
    if text.startswith(("注：", "注:")):
        return "注"
    if text.startswith(("問曰", "又問", "答曰")):
        return "问答"
    return "律文"


def build_rows(d: dict) -> list[dict]:
    rows, notes = [], []
    for t in d["tiaos"]:
        tno = t["tiao_no"]
        parent = None
        for i, p in enumerate(t["paragraphs"], start=1):
            text = p["text"].strip()
            if not text:
                continue
            layer = p.get("layer") or classify(text)
            pid = f"{d['book_id']}|{d['juan']}|{tno}|{i}"
            if layer == "律文" and parent is None:
                parent = pid
            rows.append({
                "id": pid,
                "book_id": d["book_id"],
                "work": d["work"],
                "collator": d.get("collator"),
                "edition": d["edition"],
                "dynasty": d["dynasty"],
                "period": d.get("period"),
                "juan": d["juan"],
                "pian": d.get("pian"),
                "tiao_no": tno,
                "tiao_label": t.get("tiao_label"),
                "layer": layer,
                "parent_id": None if pid == parent else parent,
                "seq": i,
                "page": p.get("page"),
                "text_cite": text,
                "glyph_status": d.get("glyph_status", "transcription"),
                "text_norm": normalize(to_sim(text)),   # 简体化后索引，兼容两种字形输入
                "verified": 0,
            })
    for line in d.get("collation", []):
        m = re.match(r"^[〔（(]\s*([^〕）)]+?)\s*[〕）)]\s*(.+)$", line.strip())
        if m:
            notes.append((d["book_id"], d["juan"], m.group(1), m.group(2)))
    return rows, notes


def main() -> int:
    files = sorted(RAW.glob("*.json"))
    if not files:
        print(f"没有找到 JSON：{RAW}")
        return 1
    if not HAS_OPENCC:
        print("⚠ 未装 opencc：简体查询可能命中不到繁体正文。")
        print("  装：pip install opencc-python-reimplemented\n")

    # 每次全量重建：重复 INSERT 会撞 id 主键，且旧卷次残留会污染检索
    if DB.exists() and "--append" not in sys.argv:
        DB.unlink()
        print(f"重建数据库（原 {DB.name} 已清除）\n")

    conn = sqlite3.connect(DB)
    conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))

    cols = ["id", "book_id", "work", "collator", "edition", "dynasty", "period",
            "juan", "pian", "tiao_no", "tiao_label", "layer", "parent_id", "seq",
            "page", "text_cite", "glyph_status", "text_norm", "verified"]
    ins = f"INSERT INTO passage ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"

    total_t = total_p = 0
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        rows, notes = build_rows(d)
        conn.executemany(ins, [[r[c] for c in cols] for r in rows])
        conn.executemany(
            "INSERT OR REPLACE INTO collation_note VALUES (?,?,?,?)", notes)
        declared = d.get("declared_tiao")
        extracted = len(d["tiaos"])
        conn.execute("INSERT OR REPLACE INTO tiao_check VALUES (?,?,?,?,?,?)",
                     (d["book_id"], d["juan"], d.get("pian"), declared,
                      extracted, 1 if declared == extracted else 0))
        total_t += extracted
        total_p += len(rows)
        flag = "✓" if declared == extracted else "✗"
        print(f"  {f.name}: {extracted} 条 / {len(rows)} 段  "
              f"条数自洽{flag}(自称 {declared})  校勘记 {len(notes)} 条")

    conn.execute("INSERT INTO passage_fts(passage_fts) VALUES('rebuild')")
    conn.commit()
    n_page = conn.execute("SELECT count(*) FROM passage WHERE page IS NULL").fetchone()[0]
    print(f"\n入库 {total_t} 条 / {total_p} 段；页码缺失 {n_page} 段")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

