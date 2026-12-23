"""
引注生成：按法学界现行体例输出引用字符串。

依据两处：
  ①《政法论坛》注释体例·古籍条：
     （朝代）作者：《书名》卷次《篇名》，点校者，出版社年份，第X页。
     并明言「不采取《书名·篇名》的脚注形式，引用已出版的古籍整理标点本或影印本，一律标明页码」
     例：（唐）长孙无忌等撰：《唐律疏议》卷一《名例》，刘俊文点校，中华书局1983年版，第2页。
  ②《法学引注手册》第8条「文中夹注古籍」：
     常见古籍短句可在正文夹注，只标书名和篇名，中圆点连接，圆括号括注。
     例：（《尚书·皋陶谟》）

本模块同时产出「夹注体」与「脚注体」，让页面正文用夹注、脚注栏用脚注体。
"""
from pathlib import Path
import sqlite3

try:
    from opencc import OpenCC
    _t2s = OpenCC("t2s")
    def to_sim(s: str) -> str:
        return _t2s.convert(s)
except Exception:
    def to_sim(s: str) -> str:
        return s

ROOT = Path(__file__).resolve().parent
DB = ROOT / "fashi.db"

# 作者按点校本著录；官修典籍《法学引注手册》允许不标作者，但古籍脚注体例要求朝代+作者
AUTHOR = "長孫無忌等撰"

# 引注用书名：期刊体例用简体通行名（《唐律疏议》），
# 与引文字形分开——引文照录繁体，书名按通行称引。二者不可混。
WORK_NAMES = {"故唐律疏議": "唐律疏议"}


def _strip_collator(edition: str) -> str:
    """edition 里可能已带「刘俊文点校、」，避免与 collator 字段重复。"""
    s = edition.split("（")[0]                      # 去网络转录附注
    s = s.replace("劉俊文點校、", "").replace("刘俊文点校、", "")
    return s.strip("，、 ")


def inline(work: str, pian: str | None) -> str:
    """夹注体：（《唐律疏议·名例》）"""
    name = WORK_NAMES.get(work, work)
    return f"（《{name}·{pian}》）" if pian else f"（《{name}》）"


def footnote(work: str, juan: str, pian: str | None, tiao_no: int | None,
             collator: str | None, edition: str, page: int | None) -> str:
    """脚注体：（唐）长孙无忌等撰：《唐律疏议》卷六《名例》第48条，
    刘俊文点校，中华书局1983年版，第148页。"""
    name = WORK_NAMES.get(work, work)
    s = f"（唐）{AUTHOR}：《{name}》{juan}"
    if pian:
        s += f"《{pian}》"
    if tiao_no:
        s += f"第{tiao_no}条"
    if collator:
        s += f"，{collator}点校"
    s += f"，{_strip_collator(edition)}"
    # 页码缺失时不得编造：显式标出待核，符合「查不到就直说」
    s += f"，第{page}页" if page else "，页码待核（须依纸本点校）"
    return s + "。"


def for_passage(pid_or_tiao: str) -> dict:
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    r = conn.execute(
        "SELECT * FROM passage WHERE id = ? OR id LIKE '%' || ? LIMIT 1",
        (pid_or_tiao, pid_or_tiao)).fetchone()
    conn.close()
    if not r:
        return {"error": f"库中无此条目：{pid_or_tiao}"}
    return {
        # 引注全用简体（期刊正文为简体）；引文本身仍取繁体 text_cite，不动
        "inline": to_sim(inline(r["work"], r["pian"])),
        "footnote": to_sim(footnote(r["work"], r["juan"], r["pian"], r["tiao_no"],
                                    r["collator"], r["edition"], r["page"])),
        "page": r["page"],
        "verified": bool(r["verified"]),
    }


if __name__ == "__main__":
    import sys
    pid = sys.argv[1] if len(sys.argv) > 1 else "卷第六|48|1"
    out = for_passage(pid)
    for k, v in out.items():
        print(f"{k:9} {v}")
