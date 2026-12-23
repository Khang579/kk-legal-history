# 一键重建：抓全书 -> 入库 -> 生成工作台 -> 导出引注清单
# 用法：.\run_all.ps1            全量重抓（30 次网络请求，约 1 分钟）
#      .\run_all.ps1 -SkipFetch 跳过抓取，直接用 data/raw 现有 JSON 重建
param([switch]$SkipFetch)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if (-not $SkipFetch) {
    Write-Host "== 1/5 抓取并解析全书 30 卷 ==" -ForegroundColor Cyan
    python parse_guoxue.py --all
    if ($LASTEXITCODE -ne 0) { Write-Host "抓取或条数体检未通过，已停止（不落盘脏数据）" -ForegroundColor Red; exit 1 }
} else {
    Write-Host "== 1/5 跳过抓取 ==" -ForegroundColor DarkGray
}

Write-Host "== 2/5 入库（全量重建）==" -ForegroundColor Cyan
python ingest.py
if ($LASTEXITCODE -ne 0) { exit 1 }

Write-Host "== 3/5 生成工作台 ==" -ForegroundColor Cyan
if (-not (Test-Path assets\scene_huawai.jpg)) {
    Write-Host "   首次运行，先取情境插画…" -ForegroundColor DarkGray
    python fetch_art.py
}
python build_workbench.py
if ($LASTEXITCODE -ne 0) { exit 1 }

Write-Host "== 4/5 导出引注清单与情境 ==" -ForegroundColor Cyan
python export_cites.py
python scenes.py

Write-Host "== 5/5 生成多文件 web 项目（../fashi-web）==" -ForegroundColor Cyan
python build_web.py
if ($LASTEXITCODE -ne 0) { exit 1 }

Write-Host "`n完成。" -ForegroundColor Green
Write-Host "  单文件版：dist\workbench.html" -ForegroundColor Green
Write-Host "  web 项目：..\fashi-web\（双击 run.ps1 起服务）" -ForegroundColor Green
Write-Host "  引注清单：data\derived\引注清单.tsv" -ForegroundColor Green
