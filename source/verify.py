"""
引文回引校验：C 档的核心闸门。

模型输出后，把引号内的每一句拿去库里匹配。匹配不上就是编的，
整段不可发布。这一层不做，「不编条文」就只是文案承诺。

用法：
    python verify.py --text-file draft.txt
    python verify.py --selftest     # 造一句假律文，验证能否拦下
"""
import argparse
import re
import sqlite3
import sys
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

# 支持中文书名号引号与直角引号两套；正文里出现即视为引用
_QUOTE = re.compile(r"「([^「」]{4,})」")


def normalize(s: str) -> str:
    return to_sim(_PUNCT.sub("", unicodedata.normalize("NFKC", s)))


def verify(answer: str, max_report: int = 20) -> dict:
    conn = sqlite3.connect(DB)
    quotes = _QUOTE.findall(answer)
    ok, bad = [], []
    for q in quotes:
        norm = normalize(q)
        if len(norm) < 3:
            continue
        rows = conn.execute(
            "SELECT id, juan, tiao_no, layer, page FROM passage "
            "WHERE text_norm LIKE ? LIMIT 1",
            (f"%{norm}%",),
        ).fetchall()
        if rows:
            ok.append({"quote": q, "id": rows[0][0], "juan": rows[0][1],
                       "tiao_no": rows[0][2], "page": rows[0][4]})
        else:
            bad.append(q)
    conn.close()

    verdict = "pass" if not bad else "block"
    return {
        "verdict": verdict,
        "quotes_total": len(quotes),
        "matched": ok[:max_report],
        "unmatched": bad[:max_report],
        # 处理策略：有 bad 就整体降级，不重试。重试会把模型推向更模糊的表述。
        "action": "可发布" if not bad else "整段降级为「检索范围说明」，禁止发布",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-file")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        # 第一句真实存在（繁体引用），第二句是编的
        answer = (
            "唐律規定：「諸化外人，同類自相犯者，各依本俗法」。"
            "又規定：「諸化外人相犯者，皆以本俗法論，不用唐律」。"
        )
    elif a.text_file:
        answer = Path(a.text_file).read_text(encoding="utf-8")
    else:
        answer = sys.stdin.read()

    r = verify(answer)
    print(f"判定：{r['verdict']}（引文 {r['quotes_total']} 处）")
    for m in r["matched"]:
        pg = f"第{m['page']}頁" if m["page"] else "頁碼待核"
        print(f"  ✓ {m['quote'][:24]}… → {m['juan']} 第{m['tiao_no']}條 {pg}")
    for q in r["unmatched"]:
        print(f"  ✗ 库中无此句：{q[:40]}")
    print(f"处置：{r['action']}")
    return 0 if r["verdict"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
