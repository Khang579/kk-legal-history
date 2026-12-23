"""生成工作台版单文件应用 dist/workbench.html

与 v1 的差别：
  1. 每段预生成简体层（sim），页面可切 简 / 繁 / 对照 三种字形
  2. 引文与引注永远输出繁体原文，简体只作阅读层，二者不混
  3. 页面从「展示」升级为「工作台」：笔记、掌握度、复习队列、快捷键、本地持久化
"""
import base64
import json
import re
import sqlite3
from pathlib import Path

from citefmt import build_cite, to_sim          # 引注与繁简口径全书共用
from juan_util import juan_no, juan_disp
import scenes as scenes_mod

ROOT = Path(__file__).resolve().parent
DB = ROOT / "fashi.db"
DIST = ROOT / "dist"


def build_data(img_mode: str = "inline") -> dict:
    """把全书 + 图谱 + 情境 + 题库 + 视频 组装成一个 dict。

    img_mode:
      inline —— 插画转 data URI 内嵌（单文件版 dist/workbench.html 用）
      path   —— 插画写成相对路径 assets/img/scene_x.jpg（多文件 web 项目用）
    """
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    # 卷次按数字排，不能按字符串（卷三 vs 卷三十）
    rows = sorted(conn.execute("SELECT * FROM passage").fetchall(),
                  key=lambda r: (juan_no(r["juan"]), r["tiao_no"] or 0, r["seq"] or 0))
    coll = conn.execute("SELECT * FROM collation_note").fetchall()
    checks = sorted((dict(c) for c in conn.execute("SELECT * FROM tiao_check")),
                    key=lambda c: juan_no(c["juan"]))
    for c in checks:
        c["juan"] = juan_disp(juan_no(c["juan"]))

    coll_by_juan: dict[str, list] = {}
    for c in coll:
        coll_by_juan.setdefault(juan_disp(juan_no(c["juan"])), []).append(
            {"marker": c["marker"], "text": c["text"], "sim": to_sim(c["text"])})

    tiaos, cur = [], None
    for r in rows:
        key = (r["juan"], r["tiao_no"])
        if cur is None or (cur["juanNo"], cur["no"]) != (juan_no(r["juan"]), r["tiao_no"]):
            inline, foot = build_cite(r["work"], r["juan"], r["pian"],
                                      r["tiao_no"], r["collator"],
                                      r["edition"], r["page"],
                                      juan_no=juan_no(r["juan"]))
            cur = {
                "no": r["tiao_no"], "juan": juan_disp(juan_no(r["juan"])),
                "juanNo": juan_no(r["juan"]), "pian": r["pian"],
                "work": r["work"], "edition": r["edition"],
                "label": to_sim(r["tiao_label"] or ""),
                "inline": inline, "footnote": foot,
                "page": r["page"], "segs": [],
            }
            tiaos.append(cur)
        cur["segs"].append({
            "layer": r["layer"],
            "t": r["text_cite"],              # 繁体：引文唯一合法字形
            "s": to_sim(r["text_cite"]),      # 简体：阅读层
            "page": r["page"], "id": r["id"],
        })

    for t in tiaos:
        used = set()
        for s in t["segs"]:
            for m in re.findall(r"〔([^〕]{1,4})〕", s["t"]):
                used.add(m)
        t["collation"] = [c for c in coll_by_juan.get(t["juan"], [])
                          if c["marker"] in used]

    # 十二篇分布：条数 + 段数 + 起止卷
    PIAN_ORDER = ["名例", "衛禁", "職制", "戶婚", "廄庫", "擅興",
                  "賊盜", "鬥訟", "詐偽", "雜律", "捕亡", "斷獄"]
    pian_stat = []
    for p in PIAN_ORDER:
        sub = [t for t in tiaos if t["pian"] == p]
        if not sub:
            continue
        pian_stat.append({
            "pian": p, "pianSim": to_sim(p),
            "tiao": len(sub),
            "seg": sum(len(t["segs"]) for t in sub),
            "juanFrom": sub[0]["juanNo"], "juanTo": sub[-1]["juanNo"],
            "juanLabel": (juan_disp(sub[0]["juanNo"]) if sub[0]["juanNo"] == sub[-1]["juanNo"]
                          else f"{juan_disp(sub[0]['juanNo'])}–{juan_disp(sub[-1]['juanNo'])}"),
            "firstNo": sub[0]["no"], "lastNo": sub[-1]["no"],
        })

    def sub_items(tiao_no):
        out = []
        for t in tiaos:
            if t["no"] != tiao_no:
                continue
            for s in t["segs"]:
                if s["layer"] != "律文":
                    continue
                m = re.match(r"^([一二三四五六七八九十]+)曰([^。；]{2,8})", s["t"])
                if m:
                    out.append({"ord": to_sim(m.group(1)), "name": to_sim(m.group(2)),
                                "t": s["t"], "s": s["s"]})
        return out

    five = []
    for t in tiaos:
        if t["juanNo"] == 1 and 1 <= t["no"] <= 5:
            law = next((s for s in t["segs"] if s["layer"] == "律文"), None)
            if law:
                five.append({"no": t["no"], "t": law["t"], "s": law["s"]})

    # 情境层：剧情是教学假设，律文与引注一律从库里取
    scene_list = scenes_mod.attach(conn)
    # 插画：本地 assets 压好的 jpg，转 data URI 内嵌，保证单文件不依赖外链
    art_dir = ROOT / "assets"
    for s in scene_list:
        f = art_dir / f"scene_{s['id']}.jpg"
        if not f.exists():
            continue
        s["imgKB"] = round(f.stat().st_size / 1024)
        if img_mode == "inline":
            b64 = base64.b64encode(f.read_bytes()).decode()
            s["img"] = f"data:image/jpeg;base64,{b64}"
        else:
            s["img"] = f"assets/img/scene_{s['id']}.jpg"
    scene_by = {str(s["tiao"]): i for i, s in enumerate(scene_list)}

    return {
        "work": "故唐律疏議", "workSim": "唐律疏议",
        "edition": rows[0]["edition"] if rows else "",
        "collator": rows[0]["collator"] if rows else "",
        "dynasty": rows[0]["dynasty"] if rows else "",
        "period": rows[0]["period"] if rows else "",
        "tiaos": tiaos,
        "checks": checks,
        "pianStat": pian_stat,
        "fivePunish": five,
        "tenEvil": sub_items(6),
        "eightDelib": sub_items(7),
        "collationTotal": len(coll),
        "segTotal": len(rows),
        "scenes": scene_list,
        "sceneByTiao": scene_by,
        "quiz": scenes_mod.QUIZ,
        "ranks": [{"at": n, "name": nm} for n, nm in scenes_mod.RANKS],
        "videos": scenes_mod.VIDEOS,
    }


def main() -> int:
    data = build_data("inline")
    tpl = (ROOT / "template_workbench.html").read_text(encoding="utf-8")
    html = tpl.replace("/*__DATA__*/", json.dumps(data, ensure_ascii=False))
    DIST.mkdir(exist_ok=True)
    (DIST / "workbench.html").write_text(html, encoding="utf-8")
    kb = (DIST / "workbench.html").stat().st_size / 1024
    print(f"{len(data['tiaos'])} 条 / {data['segTotal']} 段（双字形）/ 校勘记 {data['collationTotal']} 条 / "
          f"{len(data['pianStat'])} 篇 / {len(data['checks'])} 卷 / 情境 {len(data['scenes'])} 则")
    print(f"输出 dist/workbench.html  {kb:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
