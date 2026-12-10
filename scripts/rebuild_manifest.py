#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 fulltext/*.txt 重建 fulltext_manifest.json（用于任务中断后的清单恢复）。"""
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "fulltext_manifest.json"


def main():
    manifest = {}
    for txt in sorted((ROOT / "fulltext").rglob("*.txt")):
        if ".tmp" in txt.parts:
            continue
        text = txt.read_text(encoding="utf-8")
        m = re.search(r"^OA:.*?\|\s*License:\s*(.+)$", text, re.M)
        m2 = re.search(r"^https://doi\.org/(\S+)$", text, re.M)
        manifest[m2.group(1).strip()] = {
            "path": str(txt.relative_to(ROOT)),
            "license": (m.group(1).strip() if m else ""),
            "source": "",
            "chars": len(text),
            "date": time.strftime("%Y-%m-%d"),
        }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("已重建 manifest：%d 篇全文" % len(manifest))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
