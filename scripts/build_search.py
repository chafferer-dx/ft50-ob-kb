#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
构建 Pagefind 搜索索引（子路径安全版）：
把静态站点镜像到 <临时>/ft50-ob-kb/ 下再跑 pagefind，
使索引里存储的页面 URL 自带 /ft50-ob-kb 前缀，保证结果链接正确。
用法: python build_search.py（需先 build_site.py 与 .tools/pagefind.exe）
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "/ft50-ob-kb"
MIRROR = ROOT.parent / ".pf-mirror"
PF = ROOT / ".tools" / "pagefind.exe"


def main():
    if not PF.exists():
        print("未找到 .tools/pagefind.exe，请先运行 scripts/_install_pagefind.py")
        sys.exit(1)
    site = MIRROR / BASE.lstrip("/")
    if site.exists():
        shutil.rmtree(site)
    site.mkdir(parents=True)

    for src in ["index.html", "style.css", "papers"]:
        s = ROOT / src
        d = site / src
        if s.is_dir():
            shutil.copytree(s, d, ignore=shutil.ignore_patterns("*.md"))
        elif s.exists():
            shutil.copy2(s, d)

    print("镜像站点: %s" % site)
    # --site 指向站点根（ft50-ob-kb 目录），索引里存 /papers/... 相对路径；
    # Pagefind 运行时自动按 baseUrl（/ft50-ob-kb/）补前缀，避免双重前缀
    r = subprocess.run([str(PF), "--site", str(site)])
    if r.returncode != 0:
        sys.exit(r.returncode)

    out = ROOT / "pagefind"
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(site / "pagefind", out)
    shutil.rmtree(MIRROR)
    print("索引已重建 → %s" % out)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
