"""
抓取并解析国学导航《唐律疏議》繁体全文 -> data/raw/*.json

为什么用这个源（而不是识典古籍）：
  1. 繁体：识典 read 接口只出简体，引用字形不合「原样照录」
  2. 条次内嵌：条首带全角数字（４５、４６…），无需靠切分推定
  3. 层次标记齐全：【疏】議曰 / 注： / 問曰 / 答曰
  4. 带页码（-148-），对应点校本的页，符合法学古籍脚注「一律标明页码」的要求
  5. 校勘记另附，〔一〕〔二〕… 的改字依据正是「改字用〔〕标明」所需

识典古籍保留作校勘与溯源链接用，不再作为引用底本。

用法：
    python parse_guoxue.py 6          # 解析卷第六
    python parse_guoxue.py 6 --audit  # 只体检，不落盘
"""
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
BASE = "http://www.guoxue123.com/Shibu/0401/01tlsy/{:03d}.htm"

# 卷次中文数字（一至三十）
_CN_NUM = "〇一二三四五六七八九"
def cn_juan(n: int) -> str:
    if n <= 10:
        return "卷" + (_CN_NUM[n] if n < 10 else "十")
    if n < 20:
        return "卷第" + "十" + (_CN_NUM[n % 10] if n % 10 else "")
    return "卷第" + _CN_NUM[n // 10] + "十" + (_CN_NUM[n % 10] if n % 10 else "")

_TIAO_HEAD = re.compile(r"^[\u3000\s]*([０-９]+)[\u3000\s]*(.*)$", re.S)
_PAGE = re.compile(r"^[\-－—]\s*([０-９]{1,4})\s*[\-－—]$")
_NOTE_SPAN = re.compile(r'<span class="q">(.*?)</span>', re.S)
_BR = re.compile(r"<br\s*/?>", re.I)
_TAG = re.compile(r"<[^>]+>")
_HEAD = re.compile(r'<span class="s3">(.*?)</span>', re.S)

# 层次判定，顺序不可动
_LAYERS = (
    (("【疏】", "【疏議】", "疏議曰", "䟽議曰"), "疏议"),
    (("注：", "注:"), "注"),
    (("問曰", "又問", "答曰"), "问答"),
)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read().decode("gb18030")


def to_int(s: str) -> int:
    return int(unicodedata.normalize("NFKC", s))


def clean(s: str) -> str:
    s = _BR.sub("\n", s)
    s = _TAG.sub("", s)
    s = s.replace("&nbsp;", " ").replace("&amp;", "&")
    return s


def parse_page(raw: str, juan_no: int) -> dict:
    # 卷首行在 HTMLBUILERPART0 之前，须单独取，否则会漏掉「凡一十三條」的自称数
    # 页面上有多个 class="s3" 的 span（导航栏也是），取后面跟「凡…條」的那个
    head = ""
    for mm in re.finditer(r'<span class="s3">', raw):
        seg = raw[mm.end(): mm.end() + 500].split("</p>")[0]
        if re.search(r"凡[０-９一二三四五六七八九十百]+[條条]", seg):
            head = re.sub(r"\s+", "", clean(seg))
            break
    pian = None
    declared = None
    dm = re.search(r"凡([０-９]+|[一二三四五六七八九十百]+)[條条]", head)
    if dm:
        g = dm.group(1)
        declared = to_int(g) if re.match(r"[０-９]", g) else _cn_to_int(g)
    pm0 = re.search(r"卷[第]?[\u4e00-\u9fff]{1,3}名例|名例|衛禁|職制|戶婚|廄庫|擅興|賊盜|鬥訟|詐偽|雜律|捕亡|斷獄", head)
    if pm0:
        pian = pm0.group(0)[-2:]

    body = raw
    m = re.search(r"<!--HTMLBUILERPART0-->", raw)
    if m:
        body = raw[m.end():]

    text = clean(body)
    lines = [ln.strip("\u3000 \t\r") for ln in text.split("\n")]

    tiaos, cur = [], None
    page = None
    collation, in_coll = [], False

    for ln in lines:
        if not ln:
            continue
        if ln.startswith("校勘記") or ln.startswith("校勘记"):
            in_coll = True
            continue
        pm = _PAGE.match(ln)
        if pm:
            page = page or to_int(pm.group(1))
            continue
        # 卷首行：「故唐律疏議卷第六名例　凡一十三條」
        dm = re.search(r"凡([０-９]+|[一二三四五六七八九十百]+)[條条]", ln)
        if dm and cur is None and declared is None and len(ln) < 40:
            declared = to_int(dm.group(1)) if re.match(r"[０-９]", dm.group(1)) \
                else _cn_to_int(dm.group(1))
            pm2 = re.search(r"[）\)]?([\u4e00-\u9fff]{2})[。\s]*$", ln)
            if pm2:
                pian = pm2.group(1)
            continue
        if in_coll:
            collation.append(ln)
            continue

        tm = _TIAO_HEAD.match(ln)
        # 条首判定：全角数字 + 条次递增。不能靠「首字是諸」——
        # 卷一「６　十惡：」「７　八議：」就不以諸起头，那样会漏条。
        is_head = False
        if tm:
            no = to_int(tm.group(1))
            if not tiaos:
                # 每卷首条不一定是第 1 条（卷二起于第 8 条），故不限起始号
                is_head = no >= 1
            else:
                is_head = no == tiaos[-1]["tiao_no"] + 1
        if is_head:
            cur = {"tiao_no": to_int(tm.group(1)), "label_hint": tm.group(2)[:12],
                   "paragraphs": []}
            tiaos.append(cur)
            ln = tm.group(2)

        if cur is None:
            continue
        layer = classify(ln)
        cur["paragraphs"].append({"layer": layer, "text": ln, "page": page})

        # 律文内夹的小注（<span class="q">）另存一条，便于单独检索
        # 注已包含在 ln 内，此处不重复拆，保留原文照录
    return {
        "juan_no": juan_no,
        "juan": cn_juan(juan_no),
        "head": head,
        "pian": pian,
        "declared_tiao": declared,
        "tiaos": tiaos,
        "collation": collation,
        "first_page": page,
    }


def _cn_to_int(s: str) -> int:
    m = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7,
         "八": 8, "九": 9, "十": 10}
    if s in m:
        return m[s]
    if "十" in s:
        a, _, b = s.partition("十")
        return m.get(a, 1) * 10 + (m.get(b, 0) if b else 0)
    return 0


def classify(text: str) -> str:
    for prefixes, layer in _LAYERS:
        if text.startswith(prefixes):
            return layer
    if text.startswith(("問曰", "又問")):
        return "问答"
    return "律文"


def save(d: dict, n: int):
    RAW.mkdir(parents=True, exist_ok=True)
    out = RAW / f"tanglv_{cn_juan(n)}.json"
    payload = {
        "book_id": "GUOXUE-TLSY",
        "work": "故唐律疏議",
        "edition": "劉俊文點校、中華書局1983年版（網絡轉錄：國學導航，據以校對原書）",
        "collator": "劉俊文",
        "dynasty": "唐",
        "period": "永徽四年（653）頒行",
        "juan": d["juan"],
        "pian": d["pian"],
        "declared_tiao": d["declared_tiao"],
        "source_url": BASE.format(n),
        "glyph_status": "transcription",
        "fetch_note": "繁体转录，与宋刊、点校本字形需逐字核对后可用于正式引用",
        "tiaos": [
            {"tiao_no": t["tiao_no"], "tiao_label": t["label_hint"],
             "paragraphs": t["paragraphs"]}
            for t in d["tiaos"]
        ],
        "collation": d["collation"],
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def batch(lo: int, hi: int, audit_only: bool) -> int:
    """全书批量：逐卷抓取、体检、落盘，最后对总数。"""
    import time
    rows, total, dtot, bad = [], 0, 0, []
    for n in range(lo, hi + 1):
        try:
            d = parse_page(fetch(BASE.format(n)), n)
        except Exception as e:  # 网络或结构异常都不落盘
            print(f"卷{n:<3} 抓取失败 {type(e).__name__}: {e}")
            bad.append((n, "FETCH"))
            continue
        cnt = len(d["tiaos"])
        dc = d["declared_tiao"] or 0
        total += cnt
        dtot += dc
        ok = (dc == cnt)
        if not ok:
            bad.append((n, f"{dc}≠{cnt}"))
        if not audit_only:
            save(d, n)
        rows.append((n, d["pian"], dc, cnt, len(d["collation"]),
                     sum(len(t["paragraphs"]) for t in d["tiaos"]), ok))
        print(f"卷{n:<3} {d['pian'] or '??':<3} 自称{dc:<3} 实切{cnt:<3} "
              f"{'✓' if ok else '✗ 需人工核'}  校勘{len(d['collation']):<3} "
              f"段{rows[-1][5]}")
        time.sleep(0.8)
    print("\n" + "=" * 62)
    print(f"合计 实切 {total} 条 / 自称 {dtot} 条 / 段 "
          f"{sum(r[5] for r in rows)} / 校勘 {sum(r[4] for r in rows)} 条")
    print(f"条数自洽 {sum(1 for r in rows if r[6])}/{len(rows)} 卷", end="")
    print("" if not bad else f"   异常卷：{bad}")
    if total != dtot:
        print(f"× 总数不符：唐律全书应为 502 条，实切 {total} 条，差 {total - 502:+d}")
    else:
        print("✓ 与唐律全书 502 条相符" if total == 502 else f"· 总数 {total}")
    return 0 if not bad and total == dtot else 2


def main() -> int:
    if "--all" in sys.argv:
        return batch(1, 30, "--audit" in sys.argv)

    n = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    audit_only = "--audit" in sys.argv
    url = BASE.format(n)
    raw = fetch(url)
    d = parse_page(raw, n)

    print(f"URL      {url}")
    print(f"卷首     {d['head']}")
    print(f"篇目     {d['pian']}    自称条数 {d['declared_tiao']}")
    print(f"实切条数 {len(d['tiaos'])}   条次 {[t['tiao_no'] for t in d['tiaos']]}")
    print(f"首见页码 {d['first_page']}   校勘记行 {len(d['collation'])}")
    ok = d["declared_tiao"] == len(d["tiaos"])
    print(f"条数自洽 {'✓' if ok else '✗ 需人工核'}")
    for t in d["tiaos"][:3]:
        print(f"  {t['tiao_no']} {t['label_hint']} 段数 {len(t['paragraphs'])}")

    if audit_only:
        return 0 if ok else 2

    RAW.mkdir(parents=True, exist_ok=True)
    out = save(d, n)
    print(f"\n写入 {out}")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
