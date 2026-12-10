#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FT50 OB 文献元数据采集器
数据源: Crossref REST API + OpenAlex API（均免费，无需爬取期刊官网）
输出:   data/papers.jsonl（每行一条合并后的论文记录）、data/summary.json（采集统计）

用法:
  python collect_metadata.py --journal "Academy of Management Journal"   # 单刊试跑
  python collect_metadata.py --all                                        # 全量采集
  python collect_metadata.py --all --from-date 2026-01-01                 # 增量拉新（自动并入已有数据）
"""
import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "journals.json"
DATA_DIR = ROOT / "data"
PAPERS_PATH = DATA_DIR / "papers.jsonl"
SUMMARY_PATH = DATA_DIR / "summary.json"

# 保留的文献类型（研究论文与综述）；其余（编者按、勘误、撤稿等）统计但不入库
INCLUDE_TYPES_CR = {"journal-article"}
INCLUDE_TYPES_OA = {"article", "review"}

# OpenAlex 概念标签噪音过滤（物理/医学等歧义概念，如 "Work (physics)"；带括号的消歧标签）
CONCEPT_NOISE = re.compile(
    r"work\s*\(|physics|thermodynamics|medicine|surgery|patholog|radiology|nursing"
    r"|psycinfo|public relations"
    r"|[\(\[]",
    re.I,
)


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def http_get_json(url, params, headers, timeout=90, retries=4):
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=headers)
    last_err = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:  # noqa
            last_err = e
            time.sleep(1.5 ** attempt)
    raise RuntimeError("GET failed after retries: %s\n%s" % (url, last_err))


def fetch_crossref_works(issn, from_date, mailto):
    """按 ISSN 拉取 Crossref 上该期刊 2021 至今的全部作品。"""
    params = {
        "filter": "from-pub-date:%s" % from_date,
        "rows": 1000,
        "cursor": "*",
        "mailto": mailto,
    }
    records = {}
    cursor = "*"
    total = None
    while True:
        params["cursor"] = cursor
        data = http_get_json(
            "https://api.crossref.org/journals/%s/works" % issn,
            params,
            {"User-Agent": "ft50-ob-kb/1.0 (mailto:%s)" % mailto},
        )
        msg = data.get("message", {})
        total = msg.get("total-results", total)
        items = msg.get("items", [])
        for it in items:
            doi = (it.get("DOI") or "").strip().lower()
            if not doi:
                continue
            rec = {
                "doi": doi,
                "type": it.get("type") or "",
                "title": (it.get("title") or [""])[0].strip(),
                "authors": [],
                "year": None,
                "month": None,
                "day": None,
                "volume": it.get("volume") or "",
                "issue": it.get("issue") or "",
                "page": it.get("page") or "",
                "journal": (it.get("container-title") or [""])[0].strip(),
                "issn": issn,
                "crossref_url": it.get("URL") or "",
            }
            for a in it.get("author") or []:
                name = " ".join(x for x in [a.get("given"), a.get("family")] if x)
                rec["authors"].append({
                    "name": name.strip(),
                    "orcid": (a.get("ORCID") or "").replace("https://orcid.org/", ""),
                })
            dp = it.get("published", {}).get("date-parts", [[None]])
            if dp and dp[0]:
                rec["year"] = dp[0][0]
                if len(dp[0]) > 1:
                    rec["month"] = dp[0][1]
                if len(dp[0]) > 2:
                    rec["day"] = dp[0][2]
            records[doi] = rec
        next_cursor = msg.get("next-cursor")
        if not items or not next_cursor or (total is not None and len(records) >= total):
            break
        cursor = urllib.parse.quote(next_cursor)
        time.sleep(0.4)
    return records, total or len(records)


def reconstruct_abstract(inv):
    if not inv:
        return None
    pos = {}
    for word, idxs in inv.items():
        for i in idxs:
            pos[i] = word
    return " ".join(pos[i] for i in sorted(pos))


def get_journal_issns(issn, mailto):
    """Crossref 期刊记录 → 该刊全部 ISSN（print + electronic）。
    OpenAlex 的 issn 过滤器只匹配作品实际登记的 ISSN，因此需要全 ISSN 查询后合并。"""
    try:
        data = http_get_json(
            "https://api.crossref.org/journals/%s" % issn,
            {"mailto": mailto},
            {"User-Agent": "ft50-ob-kb/1.0 (mailto:%s)" % mailto},
        )
        msg = data.get("message", {})
        issns = {issn}
        for it in msg.get("ISSN", []) or []:
            if it:
                issns.add(it)
        return sorted(issns)
    except Exception:
        return [issn]


def _fetch_openalex_one_issn(issn, from_date, mailto):
    params = {
        "filter": "locations.source.issn:%s,from_publication_date:%s" % (issn, from_date),
        "per-page": 200,
        "page": 1,
        "mailto": mailto,
    }
    records = {}
    page = 1
    while True:
        params["page"] = page
        data = http_get_json(
            "https://api.openalex.org/works",
            params,
            {"User-Agent": "ft50-ob-kb/1.0 (mailto:%s)" % mailto},
        )
        for w in data.get("results", []):
            doi = (w.get("doi") or "").strip().lower().replace("https://doi.org/", "")
            if not doi:
                continue
            oa = w.get("open_access") or {}
            concepts = []
            for c in w.get("concepts") or []:
                if (c.get("level") or 0) >= 1 and (c.get("score") or 0) >= 0.35:
                    name = c.get("display_name", "")
                    if CONCEPT_NOISE.search(name):
                        continue
                    concepts.append({
                        "name": name,
                        "level": c.get("level"),
                        "score": round(float(c.get("score", 0)), 3),
                    })
            concepts.sort(key=lambda x: -x["score"])
            concepts = concepts[:8]
            keywords = [k.get("display_name", "") for k in (w.get("keywords") or [])][:5]
            biblio = w.get("biblio") or {}
            date = w.get("publication_date") or ""
            oid = w.get("id") or ""
            rec = {
                "doi": doi,
                "type": w.get("type") or "",
                "title": (w.get("display_name") or "").strip(),
                "authors": [],
                "year": w.get("publication_year"),
                "month": int(date[5:7]) if len(date) >= 7 else None,
                "day": int(date[8:10]) if len(date) >= 10 else None,
                "volume": biblio.get("volume") or "",
                "issue": biblio.get("issue") or "",
                "first_page": biblio.get("first_page") or "",
                "last_page": biblio.get("last_page") or "",
                "journal": ((w.get("primary_location") or {}).get("source") or {}).get("display_name") or "",
                "issn": issn,
                "abstract": reconstruct_abstract(w.get("abstract_inverted_index")),
                "concepts": concepts,
                "keywords": keywords,
                "cited_by_count": w.get("cited_by_count"),
                "oa_is_oa": oa.get("is_oa"),
                "oa_status": oa.get("oa_status"),
                "oa_url": oa.get("oa_url") or "",
                "oa_license": oa.get("license") or "",
                "openalex_id": oid,
                "openalex_url": ("https://openalex.org/" + oid.split("/")[-1]) if oid else "",
                "oa_pdf_urls": [loc.get("pdf_url") for loc in (w.get("locations") or []) if loc.get("pdf_url")],
            }
            for a in w.get("authorships") or []:
                au = a.get("author") or {}
                rec["authors"].append({
                    "name": au.get("display_name") or "",
                    "orcid": (au.get("orcid") or "").replace("https://orcid.org/", ""),
                })
            records[doi] = rec
        results = data.get("results") or []
        if not results or len(results) < 200:
            break
        page += 1
        time.sleep(0.5)
    return records


def fetch_openalex_works(issns, from_date, mailto):
    """对期刊的每个 ISSN 分别查询 OpenAlex，按 DOI 合并去重。"""
    records = {}
    for issn in issns:
        for doi, rec in _fetch_openalex_one_issn(issn, from_date, mailto).items():
            if doi not in records:
                records[doi] = rec
        time.sleep(0.5)
    return records


def finalize(doi, cr, oa, canonical_name):
    r = {}
    r["doi"] = doi
    r["title"] = ((oa["title"] if oa else "") or (cr["title"] if cr else "")).strip()
    r["editorial"] = r["title"].lower().startswith("from the editors")
    r["journal"] = canonical_name
    r["issn"] = (cr["issn"] if cr else oa["issn"])
    r["type_crossref"] = cr["type"] if cr else ""
    r["type_openalex"] = oa["type"] if oa else ""
    r["year"] = (cr["year"] if cr and cr["year"] else (oa["year"] if oa else None))
    r["month"] = (cr["month"] if cr and cr["month"] else (oa["month"] if oa else None))
    r["day"] = (cr["day"] if cr and cr["day"] else (oa["day"] if oa else None))
    r["volume"] = (cr["volume"] if cr and cr["volume"] else (oa["volume"] if oa else ""))
    r["issue"] = (cr["issue"] if cr and cr["issue"] else (oa["issue"] if oa else ""))
    r["first_page"] = (oa["first_page"] if oa else "")
    r["last_page"] = (oa["last_page"] if oa else "")
    r["page"] = (cr["page"] if cr else "")
    r["authors"] = (oa["authors"] if oa and oa["authors"] else (cr["authors"] if cr else []))
    r["abstract"] = (oa["abstract"] if oa else None)
    r["concepts"] = (oa["concepts"] if oa else [])
    r["keywords"] = (oa["keywords"] if oa else [])
    r["cited_by_count"] = (oa["cited_by_count"] if oa else None)
    r["oa_is_oa"] = (oa["oa_is_oa"] if oa else None)
    r["oa_status"] = (oa["oa_status"] if oa else None)
    r["oa_url"] = (oa["oa_url"] if oa else "")
    r["oa_license"] = (oa["oa_license"] if oa else "")
    r["openalex_id"] = (oa["openalex_id"] if oa else "")
    r["oa_pdf_urls"] = (oa["oa_pdf_urls"] if oa else [])
    r["doi_url"] = "https://doi.org/" + doi
    r["sources"] = ["openalex", "crossref"] if oa else ["crossref"]
    return r


def keep_record(rec):
    """过滤：只保留研究论文与综述，剔除编者按/勘误/撤稿/补充材料等。"""
    if rec["doi"].lower().endswith(".supp"):
        return False
    if rec["type_crossref"]:
        return rec["type_crossref"] in INCLUDE_TYPES_CR
    return rec["type_openalex"] in INCLUDE_TYPES_OA


def collect_journal(journal, from_date, mailto, from_year):
    name, issn = journal["name"], journal["issn"]
    print("[%s] 采集 Crossref ..." % name)
    cr, cr_total = fetch_crossref_works(issn, from_date, mailto)
    print("[%s] Crossref 返回 %d 条（合计 %d）" % (name, len(cr), cr_total))
    time.sleep(0.5)
    issns = get_journal_issns(issn, mailto)
    print("[%s] 采集 OpenAlex（ISSN: %s）..." % (name, ", ".join(issns)))
    # OpenAlex 用在线发表日期，比纸刊早；窗口往前推 1 年，避免漏掉
    # 2020 在线首发、2021 进刊的论文，合并时再按年份过滤
    lookback = datetime.strptime(from_date, "%Y-%m-%d").replace(year=from_year - 1).strftime("%Y-%m-%d")
    oa = fetch_openalex_works(issns, lookback, mailto)
    print("[%s] OpenAlex 返回 %d 条（窗口自 %s）" % (name, len(oa), lookback))

    merged = {}
    dropped = {}
    for doi, cr_rec in cr.items():
        rec = finalize(doi, cr_rec, oa.get(doi), name)
        if keep_record(rec):
            merged[doi] = rec
        else:
            t = rec["type_crossref"] or rec["type_openalex"] or "unknown"
            dropped[t] = dropped.get(t, 0) + 1
    for doi, oa_rec in oa.items():
        if doi in cr:
            continue
        rec = finalize(doi, None, oa_rec, name)
        if (rec["year"] or 0) < from_year:
            continue
        if keep_record(rec):
            merged[doi] = rec
        else:
            t = rec["type_openalex"] or "unknown"
            dropped[t] = dropped.get(t, 0) + 1

    stats = {
        "name": name,
        "issn": issn,
        "crossref_total": cr_total,
        "openalex_total": len(oa),
        "merged_kept": len(merged),
        "dropped": dropped,
        "with_abstract": sum(1 for r in merged.values() if r["abstract"]),
        "oa_count": sum(1 for r in merged.values() if r["oa_is_oa"]),
        "by_year": {},
    }
    for r in merged.values():
        y = str(r["year"] or "unknown")
        stats["by_year"][y] = stats["by_year"].get(y, 0) + 1
    stats["by_year"] = dict(sorted(stats["by_year"].items()))
    return merged, stats


def main():
    parser = argparse.ArgumentParser(description="FT50 OB 文献元数据采集")
    parser.add_argument("--journal", help="仅采集指定期刊（名称子串匹配）")
    parser.add_argument("--all", action="store_true", help="采集全部 include=true 的期刊")
    parser.add_argument("--from-date", help="起始日期 YYYY-MM-DD（默认取配置文件）")
    args = parser.parse_args()

    cfg = load_config()
    mailto = cfg.get("contact_email", "researcher@example.com")
    from_date = args.from_date or cfg.get("from_date", "2021-01-01")
    journals = [j for j in cfg["journals"] if j.get("include", True)]
    if args.journal:
        journals = [j for j in journals if args.journal.lower() in j["name"].lower()]
        if not journals:
            print("未找到匹配期刊: %s" % args.journal)
            sys.exit(1)

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # 增量模式：并入已有数据
    existing = {}
    if PAPERS_PATH.exists():
        with open(PAPERS_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    r = json.loads(line)
                    existing[r["doi"]] = r

    all_records = dict(existing)
    summary = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
               "from_date": from_date, "journals": [], "total": 0}
    for journal in journals:
        merged, stats = collect_journal(journal, from_date, mailto, int(from_date[:4]))
        summary["journals"].append(stats)
        for doi, rec in merged.items():
            all_records[doi] = rec  # 增量更新：同 DOI 覆盖
        print("  -> 入库 %d 篇 | 有摘要 %d | OA %d\n" %
              (stats["merged_kept"], stats["with_abstract"], stats["oa_count"]))

    order = {j["name"]: i for i, j in enumerate(cfg["journals"])}
    rows = sorted(
        all_records.values(),
        key=lambda r: (order.get(r["journal"], 99), r["year"] or 0, r["month"] or 0, r["title"]),
    )
    with open(PAPERS_PATH, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary["total"] = len(rows)
    summary["with_abstract_total"] = sum(1 for r in rows if r["abstract"])
    summary["oa_total"] = sum(1 for r in rows if r["oa_is_oa"])
    with open(SUMMARY_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("=" * 60)
    print("完成：共 %d 篇（有摘要 %d，OA %d）" %
          (summary["total"], summary["with_abstract_total"], summary["oa_total"]))
    print("输出: %s / %s" % (PAPERS_PATH, SUMMARY_PATH))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
