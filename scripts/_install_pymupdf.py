#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零依赖安装 PyMuPDF：从 PyPI 下载 win_amd64 abi3 wheel，解压到 .deps/（无需 pip）。"""
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPS = ROOT / ".deps"


def get_json(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def main():
    info = get_json("https://pypi.org/pypi/pymupdf/json")
    ver = info["info"]["version"]
    cand = None
    for u in info["urls"]:
        fn = u["filename"]
        if fn.endswith("win_amd64.whl") and "abi3" in fn and u.get("packagetype") == "bdist_wheel":
            if "cp311-abi3" in fn or "cp310-abi3" in fn:
                cand = u
                break
    if cand is None:
        for u in info["urls"]:
            fn = u["filename"]
            if fn.endswith("win_amd64.whl") and "abi3" in fn:
                cand = u
                break
    assert cand, "未找到 win_amd64 abi3 wheel"
    print("pymupdf 版本: %s | wheel: %s" % (ver, cand["filename"]))

    whl = ROOT / ".tmp-wheel.zip"
    print("下载 %s ..." % cand["url"])
    whl.write_bytes(urllib.request.urlopen(cand["url"], timeout=180).read())

    DEPS.mkdir(exist_ok=True)
    with zipfile.ZipFile(whl) as z:
        z.extractall(DEPS)
    whl.unlink()

    sys.path.insert(0, str(DEPS))
    import fitz  # noqa
    print("fitz 导入成功，PyMuPDF 已就绪 → %s" % DEPS)


if __name__ == "__main__":
    main()
