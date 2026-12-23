"""导出全书引注清单：data/derived/引注清单.tsv

给写作直接用：一条一行，含夹注体、脚注体、首句（繁体）。
页码一律写「待核」，不填任何未经纸本核对的页码。
"""
import csv
import sqlite3
from pathlib import Path

from juan_util import juan_no, juan_disp
from build_workbench import build_cite

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "derived" / "引注清单.tsv"


def main() -> int:
    conn = sqlite3.connect(ROOT / "fashi.db")
    conn.row_factory = sqlite3.Row
    # 每条取首段律文（同一卷同一条可能有多段被归为律文，导引注只需一条）
    rows = conn.execute(
        "SELECT * FROM passage WHERE layer='律文' "
        "ORDER BY tiao_no, seq").fetchall()
    seen, picked = set(), []
    for r in rows:
        if r["tiao_no"] in seen:
            continue
        seen.add(r["tiao_no"])
        picked.append(r)
    rows = sorted(picked, key=lambda r: (juan_no(r["juan"]), r["tiao_no"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["条号", "卷", "篇", "夹注体", "脚注体", "首句（繁体）", "页码"])
        for r in rows:
            inline, foot = build_cite(r["work"], r["juan"], r["pian"], r["tiao_no"],
                                      r["collator"], r["edition"], r["page"],
                                      juan_no=juan_no(r["juan"]))
            w.writerow([r["tiao_no"], juan_disp(juan_no(r["juan"])), r["pian"],
                        inline, foot, r["text_cite"][:40],
                        r["page"] if r["page"] else "待核"])
    print(f"导出 {len(rows)} 条 -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
