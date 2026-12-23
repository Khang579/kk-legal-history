"""引注格式化：夹注体与脚注体，全书共用一份口径。

体例依据：
  《政法论坛》注释体例·古籍条：标书名、卷次、篇名、点校者、版本、页码，不用「书名·篇名」。
  《法学引注手册》第 8 条：正文夹注只标书名与篇名，中圆点连接、圆括号括注。
页码一律来自库中 page 字段；为空则输出「页码待核」，不编造。
"""
AUTHOR_SIM = "长孙无忌等撰"
WORK_SIM = {"故唐律疏議": "唐律疏议"}

try:
    from opencc import OpenCC
    _cc = OpenCC("t2s")

    def to_sim(s: str) -> str:
        return _cc.convert(s)
except Exception:
    def to_sim(s: str) -> str:
        return s


def build_cite(work, juan, pian, tiao_no, collator, edition, page, juan_no=None):
    name = WORK_SIM.get(work, work)
    if juan_no is not None:
        from juan_util import juan_disp
        juan = juan_disp(juan_no)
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
