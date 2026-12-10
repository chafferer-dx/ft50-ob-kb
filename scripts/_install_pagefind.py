#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零依赖安装 Pagefind 二进制到 .tools/（用于本地构建搜索索引）。"""
import io
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / ".tools"

VERSION = "1.6.0"
URL = ("https://github.com/CloudCannon/pagefind/releases/download/v%s/"
       "pagefind-v%s-x86_64-pc-windows-msvc.tar.gz" % (VERSION, VERSION))


def main():
    TOOLS.mkdir(exist_ok=True)
    print("下载 %s ..." % URL)
    data = urllib.request.urlopen(URL, timeout=240).read()
    tarfile.open(fileobj=io.BytesIO(data), mode="r:gz").extractall(TOOLS)
    exe = TOOLS / "pagefind.exe"
    assert exe.exists(), "解压后未找到 pagefind.exe"
    print("pagefind.exe 已就绪 → %s" % exe)


if __name__ == "__main__":
    main()
