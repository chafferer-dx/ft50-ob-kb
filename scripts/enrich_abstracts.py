#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
摘要补全：对缺少摘要的论文逐 DOI 查询 Semantic Scholar，补回摘要与 TLDR 一句话总结。
（OBHDP/ASQ 等期刊在 Crossref/OpenAlex 里摘要缺失，S2 自有管道可补一部分）
用法:
  python enrich_abstracts.py --limit 5     # 试跑
  python enrich_abstracts.py --all         # 全部缺摘要论文
"""
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPERS_PATH = ROOT / "data" / "papers.jsonl"

UA = {"User-Agent": "ft50-ob-kb/1.0 (research literature collection)"}


def s2_lookup(doi, timeout=60, retries=3):
    url = ("https://api.semanticscholar.org/graph/v1/paper/DOI:%s"
           "?fields=title,abstract,tldr,year" % urllib.parse.quote(doi))
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 429:
                time.sleep(6 * (attempt + 1))
            last_err = e
        except Exception as e:  # noqa
            last_err = e
            time.sleep(2)
    if last_err:
        print("  查询失败: %s" % last_err)
    return None


def main():
    parser = argparse.ArgumentParser(description="摘要补全（Semantic Scholar）")
    parser.add_argument("--limit", type=int, help="最多处理 N 篇")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--recent", action="store_true",
                        help="仅处理近一年论文（增量更新用）")
    args = parser.parse_args()

    import datetime
    recent_year = datetime.date.today().year - 1

    rows = [json.loads(l) for l in PAPERS_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    missing = [r for r in rows if not r.get("abstract")]
    if args.recent:
        missing = [r for r in missing if (r.get("year") or 0) >= recent_year]
    print("缺摘要论文: %d / %d（recent=%s）" % (len(missing), len(rows), args.recent))

    got_abstract = got_tldr = not_found = 0
    n = 0
    for rec in missing:
        if args.limit and n >= args.limit:
            break
        n += 1
        d = s2_lookup(rec["doi"])
        if d is None:
            not_found += 1
            time.sleep(2.5)
            continue
        if d.get("abstract"):
            rec["abstract"] = d["abstract"]
            rec["abstract_source"] = "semantic_scholar"
            got_abstract += 1
        if d.get("tldr") and d["tldr"].get("text"):
            rec["tldr"] = d["tldr"]["text"]
            got_tldr += 1
        if n % 20 == 0:
            print("  进度 %d/%d | 补摘要 %d | TLDR %d | 未找到 %d" %
                  (n, len(missing), got_abstract, got_tldr, not_found))
        time.sleep(2.5)

    PAPERS_PATH.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8")
    print("=" * 60)
    print("完成: 处理 %d 篇 | 补摘要 %d | 补 TLDR %d | S2 无记录 %d" %
          (n, got_abstract, got_tldr, not_found))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
