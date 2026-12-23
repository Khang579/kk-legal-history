"""把工作台拆成一个正经的前端项目：fashi-web/

产物结构
  fashi-web/
    index.html                # 只剩结构，样式与脚本外链
    assets/css/app.css        # 原 <style> 整块
    assets/js/data.js         # const DB = {...}  全书数据（简体层/繁体层/引注/情境/题库/视频）
    assets/js/app.js          # 页面逻辑（状态、渲染、错题回流、快捷键）
    assets/img/scene_*.jpg    # 12 张插画，真文件，相对路径引用（不再 base64）
    server.py / run.ps1       # 本地起服务（推荐，避免 file:// 的各种限制）
    README.md                 # 怎么跑、目录说明、数据口径、已知缺陷

为什么同时留单文件版：dist/workbench.html 是「一个文件就能带走、能发链接」的形态；
这个 web 项目版是「能改、能拆、能上服务器」的形态。两者同源，都由 template_workbench.html 生成。
"""
import json
import re
import shutil
from pathlib import Path

import build_workbench as bw

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "fashi-web"

TPL = ROOT / "template_workbench.html"
ART = ROOT / "assets"


def split_template(tpl: str, data_json: str):
    """把模板拆成 index.html / app.css / app.js / data.js 四块。"""
    m_css = re.search(r"<style>(.*?)</style>", tpl, re.S)
    if not m_css:
        raise SystemExit("模板里找不到 <style> 块")
    css = m_css.group(1)

    m_js = re.search(r"<script>(.*?)</script>\s*</body>", tpl, re.S)
    if not m_js:
        raise SystemExit("模板里找不到主 <script> 块")
    js = m_js.group(1)

    # 数据行：const DB = {...};  单独抽成 data.js
    i = js.find("const DB = ")
    if i < 0:
        raise SystemExit("模板脚本里找不到 const DB 数据行")
    j = js.find("\n", i)
    db_line = js[i:j].rstrip()
    if not db_line.endswith(";"):
        db_line += ";"
    app_js = js[j:].lstrip("\n")

    html = tpl
    html = html.replace(m_css.group(0),
                        '<link rel="stylesheet" href="assets/css/app.css">')
    html = html.replace(
        m_js.group(0),
        '<script src="assets/js/data.js"></script>\n'
        '<script src="assets/js/app.js"></script>\n</body>')
    return html, css, app_js, db_line.replace("/*__DATA__*/", data_json)


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "assets" / "css").mkdir(parents=True)
    (OUT / "assets" / "js").mkdir(parents=True)
    (OUT / "assets" / "img").mkdir(parents=True)

    # 1) 数据：插画走相对路径
    data = bw.build_data("path")
    data_json = json.dumps(data, ensure_ascii=False)

    # 2) 拆模板
    tpl = TPL.read_text(encoding="utf-8")
    html, css, app_js, db_js = split_template(tpl, data_json)

    (OUT / "index.html").write_text(html, encoding="utf-8")
    (OUT / "assets" / "css" / "app.css").write_text(css, encoding="utf-8")
    (OUT / "assets" / "js" / "app.js").write_text(app_js, encoding="utf-8")
    (OUT / "assets" / "js" / "data.js").write_text(
        "/* 唐律疏议全书数据：由 build_web.py 从 fashi.db 生成，勿手改 */\n"
        + db_js + "\n", encoding="utf-8")

    # 3) 插画
    n_img = 0
    for jpg in sorted(ART.glob("scene_*.jpg")):
        shutil.copy2(jpg, OUT / "assets" / "img" / jpg.name)
        n_img += 1

    # 4) 本地起服务的入口
    (OUT / "server.py").write_text(
        '"""本地预览：python server.py 8765，然后浏览器开 http://127.0.0.1:8765/"""\n'
        "import http.server, socketserver, sys, webbrowser\n\n"
        "PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765\n"
        "HOST = '127.0.0.1'\n\n"
        "if __name__ == '__main__':\n"
        "    socketserver.TCPServer.allow_reuse_address = True\n"
        "    with socketserver.TCPServer((HOST, PORT),\n"
        "                                 http.server.SimpleHTTPRequestHandler) as srv:\n"
        "        print(f'唐律疏议·明律阁  http://{HOST}:{PORT}/   (Ctrl+C 停止)')\n"
        "        webbrowser.open(f'http://{HOST}:{PORT}/')\n"
        "        try:\n"
        "            srv.serve_forever()\n"
        "        except KeyboardInterrupt:\n"
        "            print('\\n已停止')\n",
        encoding="utf-8")

    (OUT / "run.ps1").write_text(
        "# 双击或右键「使用 PowerShell 运行」：起本地服务并打开浏览器\n"
        "python \"$PSScriptRoot\\server.py\" 8765\n",
        encoding="utf-8")

    kb_data = (OUT / "assets" / "js" / "data.js").stat().st_size / 1024
    print(f"web 项目 -> {OUT}")
    print(f"  index.html {len(html)/1024:.1f} KB / app.css {len(css)/1024:.1f} KB / "
          f"app.js {len(app_js)/1024:.1f} KB / data.js {kb_data:.0f} KB / 插画 {n_img} 张")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
