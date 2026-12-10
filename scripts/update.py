#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键更新：增量采集 → OA 全文富化 → 重建知识库。
用法: python scripts/update.py
之后 git add -A && git commit && git push 即可触发 Pages 自动部署。
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(script, *args):
    print("\n" + "=" * 60)
    print(">>> python scripts/%s %s" % (script, " ".join(args)))
    p = subprocess.run([PY, str(ROOT / "scripts" / script), *args], cwd=ROOT)
    if p.returncode != 0:
        print("!!! %s 失败，终止" % script)
        sys.exit(p.returncode)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    run("collect_metadata.py", "--all")
    run("enrich_abstracts.py", "--all", "--recent")
    run("fetch_fulltext.py", "--all")
    run("build_vectors.py", "--all")
    run("build_topics.py", "--k", "16")
    run("build_kb.py")
    run("build_site.py")
    run("build_search.py")
    print("\n更新完成。提交并推送以部署：git add -A && git commit -m update && git push")
