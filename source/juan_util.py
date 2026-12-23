"""卷次处理：库里 juan 字段格式混杂（卷一 / 卷第十一 / 卷第二十），
显示要统一成「卷十一」，排序必须按数字，不能按字符串。
"""
_CN = "〇一二三四五六七八九"


def juan_no(s: str) -> int:
    """卷第十一 / 卷十一 / 卷一 -> 11 / 11 / 1"""
    t = (s or "").replace("卷", "").replace("第", "").strip()
    if not t:
        return 0
    if t == "十":
        return 10
    if "十" in t:
        a, _, b = t.partition("十")
        return (_CN.index(a) if a else 1) * 10 + (_CN.index(b) if b else 0)
    return _CN.index(t)


def juan_disp(n: int) -> str:
    """1 -> 卷一, 11 -> 卷十一, 30 -> 卷三十"""
    if n < 10:
        return "卷" + _CN[n]
    if n == 10:
        return "卷十"
    if n < 20:
        return "卷十" + _CN[n % 10]
    return "卷" + _CN[n // 10] + "十" + (_CN[n % 10] if n % 10 else "")


def juan_disp_of(s: str) -> str:
    return juan_disp(juan_no(s))
