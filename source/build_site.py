"""从 fashi.db 生成单文件静态站点 dist/index.html

数据内联（file:// 下不能 fetch），引注字符串在构建时算好，
页面不需要联网、不需要后端。
"""
import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "fashi.db"
DIST = ROOT / "dist"

# 与 cite.py 同一套体例：引注用简体，引文保留繁体
AUTHOR_SIM = "长孙无忌等撰"
WORK_SIM = {"故唐律疏議": "唐律疏议"}


def to_sim(s: str) -> str:
    try:
        from opencc import OpenCC
        return OpenCC("t2s").convert(s)
    except Exception:
        return s


def build_cite(work, juan, pian, tiao_no, collator, edition, page):
    name = WORK_SIM.get(work, work)
    inline = f"（《{name}·{pian}》）" if pian else f"（《{name}》）"
    s = f"（唐）{AUTHOR_SIM}：《{name}》{juan}"
    if pian:
        s += f"《{pian}》"
    if tiao_no:
        s += f"第{tiao_no}条"
    if collator:
        s += f"，{collator}点校"
    ed = edition.split("（")[0].replace("劉俊文點校、", "").replace("刘俊文点校、", "")
    s += f"，{ed}"
    s += f"，第{page}页" if page else "，页码待核（须依纸本点校）"
    return to_sim(inline), to_sim(s + "。")


def main() -> int:
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        "SELECT * FROM passage ORDER BY juan, tiao_no, seq").fetchall()
    coll = conn.execute("SELECT * FROM collation_note").fetchall()
    checks = conn.execute("SELECT * FROM tiao_check ORDER BY juan").fetchall()

    # 校勘记按卷归组
    coll_by_juan: dict[str, list] = {}
    for c in coll:
        coll_by_juan.setdefault(c["juan"], []).append(
            {"marker": c["marker"], "text": c["text"]})

    tiaos, cur = [], None
    for r in rows:
        key = (r["juan"], r["tiao_no"])
        if cur is None or (cur["juan"], cur["no"]) != key:
            inline, foot = build_cite(r["work"], r["juan"], r["pian"],
                                      r["tiao_no"], r["collator"],
                                      r["edition"], r["page"])
            cur = {
                "no": r["tiao_no"], "juan": r["juan"], "pian": r["pian"],
                "work": r["work"], "label": r["tiao_label"],
                "inline": inline, "footnote": foot,
                "page": r["page"], "segs": [],
            }
            tiaos.append(cur)
        cur["segs"].append({
            "layer": r["layer"], "text": r["text_cite"],
            "page": r["page"], "id": r["id"],
        })

    # 校勘记挂到条：按条内出现的〔N〕标记匹配
    for t in tiaos:
        used = set()
        for s in t["segs"]:
            for m in re.findall(r"〔([^〕]{1,4})〕", s["text"]):
                used.add(m)
        t["collation"] = [c for c in coll_by_juan.get(t["juan"], [])
                          if c["marker"] in used]

    # 十恶、八议子目（真实取自律文段落，不另造）
    def sub_items(tiao_no: int) -> list[dict]:
        out = []
        for t in tiaos:
            if t["no"] != tiao_no:
                continue
            for s in t["segs"]:
                if s["layer"] != "律文":
                    continue
                m = re.match(r"^([一二三四五六七八九十]+)曰([^。；]{2,8})", s["text"])
                if m:
                    out.append({"ord": m.group(1), "name": m.group(2),
                                "text": s["text"]})
        return out

    five = []
    for t in tiaos:
        if t["juan"] == "卷一" and 1 <= t["no"] <= 5:
            law = next((s["text"] for s in t["segs"] if s["layer"] == "律文"), "")
            five.append({"no": t["no"], "text": law})

    data = {
        "work": "故唐律疏議",
        "edition": rows[0]["edition"] if rows else "",
        "collator": rows[0]["collator"] if rows else "",
        "dynasty": rows[0]["dynasty"] if rows else "",
        "period": rows[0]["period"] if rows else "",
        "tiaos": tiaos,
        "checks": [dict(c) for c in checks],
        "fivePunish": five,
        "tenEvil": sub_items(6),
        "eightDelib": sub_items(7),
        "collationTotal": len(coll),
        "segTotal": len(rows),
    }

    DIST.mkdir(exist_ok=True)
    tpl = (ROOT / "template.html").read_text(encoding="utf-8")
    html = tpl.replace("/*__DATA__*/", json.dumps(data, ensure_ascii=False))
    (DIST / "index.html").write_text(html, encoding="utf-8")

    kb = (DIST / "index.html").stat().st_size / 1024
    print(f"{len(tiaos)} 条 / {len(rows)} 段 / 校勘记 {len(coll)} 条")
    print(f"十恶子目 {len(data['tenEvil'])}  八议子目 {len(data['eightDelib'])}  "
          f"五刑条 {len(five)}")
    print(f"输出 dist/index.html  {kb:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
