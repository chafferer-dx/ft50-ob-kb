#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零依赖安装 onnxruntime 到 .deps/（cp312 win_amd64 wheel，免 pip）。"""
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPS = ROOT / ".deps"


def main():
    print("查询 onnxruntime 最新版本 ...")
    info = json.loads(urllib.request.urlopen("https://pypi.org/pypi/onnxruntime/json", timeout=60).read())
    ver = info["info"]["version"]
    cand = None
    for u in info["urls"]:
        fn = u["filename"]
        if fn.endswith("win_amd64.whl") and "cp312" in fn and u.get("packagetype") == "bdist_wheel":
            cand = u
            break
    assert cand, "未找到 cp312 win_amd64 wheel"
    print("版本 %s | %s" % (ver, cand["filename"]))
    print("下载 %s ..." % cand["url"])
    data = urllib.request.urlopen(cand["url"], timeout=900).read()
    DEPS.mkdir(exist_ok=True)
    zipfile.ZipFile(io.BytesIO(data)).extractall(DEPS)
    sys.path.insert(0, str(DEPS))
    import onnxruntime  # noqa
    print("onnxruntime %s 已就绪 → %s" % (onnxruntime.__version__, DEPS))


if __name__ == "__main__":
    main()
