"""情境插画：下载 -> 压到能塞进单文件网页的尺寸 -> 存 assets/。

纪律：这些图是「示意图」，不是史料图像。生成模型只按场景描述作画，
年代与器物细节未逐项考订；页面上一律挂「示意图 · 非史料图像」标签，
不作为史料引用，也不作为服饰、建筑的复原依据。
"""
import io
import json
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"

# 场景 id -> (文件名, 生成图 URL)
IMAGES = {
    "huawai":      ("西市争讼", "https://aka.doubaocdn.com/s/yaIi3EICpU"),
    "bayi":        ("大理议厅", "https://aka.doubaocdn.com/s/ZxQwee6Ssf"),
    "shie":        ("赦书到县", "https://aka.doubaocdn.com/s/CdvMoJRNDK"),
    "laoxiao":     ("老小问年", "https://aka.doubaocdn.com/s/5tYWRWjBYg"),
    "xiangyin":    ("同居相隐", "https://aka.doubaocdn.com/s/bKPmzdv5Ag"),
    "wuzhengtiao": ("刑部检律", "https://aka.doubaocdn.com/s/2iOLOQdGwJ"),
    "baogu":       ("县衙验伤", "https://aka.doubaocdn.com/s/LGhf46WUGC"),
    "fuzhai":      ("绢肆索债", "https://aka.doubaocdn.com/s/D3RHE79cDY"),
    "yuedu":       ("越度关塞", "https://aka.doubaocdn.com/s/3hATq1g22n"),
    "liangjian":   ("良贱为婚", "https://aka.doubaocdn.com/s/hVM5Nskt9W"),
    "qiedao":      ("窃绢计赃", "https://aka.doubaocdn.com/s/GJlpuv8fGt"),
    "kaoqiu":      ("拷囚过三度", "https://aka.doubaocdn.com/s/hk56FPRsON"),
}

WIDTH, QUALITY = 1000, 82


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=60).read()


def shrink(raw: bytes) -> bytes:
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if im.width > WIDTH:
        im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    return buf.getvalue()


def main() -> int:
    ASSETS.mkdir(exist_ok=True)
    manifest = []
    for sid, (name, url) in IMAGES.items():
        dest = ASSETS / f"scene_{sid}.jpg"
        if not dest.exists():
            raw = fetch(url)
            dest.write_bytes(shrink(raw))
        kb = dest.stat().st_size / 1024
        manifest.append({"id": sid, "name": name, "file": dest.name, "kb": round(kb)})
        print(f"  {dest.name:<24} {kb:6.1f} KB  {name}")
    (ASSETS / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(m["kb"] for m in manifest)
    print(f"合计 {len(manifest)} 张 / {total:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
