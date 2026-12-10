#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知识库生成器：papers.jsonl → GitHub 知识库（markdown + 分类索引 + 搜索首页）
结构:
  papers/<期刊slug>/<年份>/<doi-slug>.md   单篇论文（frontmatter + 摘要 + 链接）
  papers/index.md                         按期刊浏览
  papers/<期刊slug>/index.md              按年份浏览
  papers/<期刊slug>/<年份>/index.md        按论文浏览
  index.md                                搜索首页（Pagefind UI + 期刊统计）
用法: python build_kb.py
"""
import json
import os
import re
import sys
import time
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
PAPERS_PATH = DATA_DIR / "papers.jsonl"
SUMMARY_PATH = DATA_DIR / "summary.json"
FULLTEXT_MANIFEST = DATA_DIR / "fulltext_manifest.json"
PAPERS_DIR = ROOT / "papers"

# OpenAlex 概念标签噪音过滤（物理/医学等歧义概念；带括号的 wikidata 消歧标签如 Value (mathematics)）
CONCEPT_NOISE = re.compile(
    r"work\s*\(|physics|thermodynamics|medicine|surgery|patholog|radiology|nursing"
    r"|psycinfo|public relations"
    r"|[\(\[]",
    re.I,
)


def clean_concepts(rec):
    out = []
    for c in rec.get("concepts", []):
        if (c.get("level") or 0) < 1 or (c.get("score") or 0) < 0.35:
            continue
        if CONCEPT_NOISE.search(c["name"]):
            continue
        out.append(c["name"])
    return out[:8]


def slugify(text):
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text


def doi_slug(doi):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", doi)


def yaml_quote(s):
    # YAML 双引号字符串：转义反斜杠与双引号
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def yaml_list(items):
    return "[" + ", ".join(yaml_quote(str(x)) for x in items) + "]"


def render_paper(rec, ft_map=None, utd24=False):
    """渲染单篇论文的 markdown（YAML frontmatter + 正文）。
    ft_map: doi -> {text, license, source, rel_path}（OA 全文提取文本）。"""
    ft_map = ft_map or {}
    ft = ft_map.get(rec["doi"])
    L = []
    L.append("---")
    L.append("title: %s" % yaml_quote(rec["title"]))
    L.append("journal: %s" % yaml_quote(rec["journal"]))
    L.append("year: %s" % (rec["year"] or ""))
    if rec.get("month"):
        L.append("month: %s" % rec["month"])
    if rec.get("day"):
        L.append("day: %s" % rec["day"])
    if rec.get("volume"):
        L.append("volume: %s" % yaml_quote(rec["volume"]))
    if rec.get("issue"):
        L.append("issue: %s" % yaml_quote(rec["issue"]))
    pages = rec.get("page") or ""
    if not pages and (rec.get("first_page") or rec.get("last_page")):
        pages = "%s-%s" % (rec.get("first_page", ""), rec.get("last_page", ""))
    if pages:
        L.append("pages: %s" % yaml_quote(pages))
    L.append("doi: %s" % yaml_quote(rec["doi"]))
    authors = [a.get("name", "") for a in rec.get("authors", []) if a.get("name")]
    L.append("authors: %s" % yaml_list(authors))
    if rec.get("editorial"):
        L.append("editorial: true")
    if rec.get("cited_by_count") is not None:
        L.append("cited_by: %s" % rec["cited_by_count"])
    if rec.get("oa_status"):
        L.append("oa_status: %s" % yaml_quote(rec["oa_status"]))
    if rec.get("oa_license"):
        L.append("oa_license: %s" % yaml_quote(rec["oa_license"]))
    if rec.get("oa_url"):
        L.append("oa_url: %s" % yaml_quote(rec["oa_url"]))
    concepts = clean_concepts(rec)
    if concepts:
        L.append("concepts: %s" % yaml_list(concepts))
    if rec.get("keywords"):
        L.append("keywords: %s" % yaml_list(rec["keywords"]))
    if utd24:
        L.append("utd24: true")
    if ft:
        L.append("fulltext: true")
    L.append("---")
    L.append("")

    L.append("# %s" % rec["title"])
    L.append("")
    L.append("**期刊列表**: %s" % ("FT50 · UTD24" if utd24 else "FT50"))
    L.append("")
    cite = rec["journal"]
    if rec.get("year"):
        cite += ", %s" % rec["year"]
    if rec.get("volume"):
        cite += ", %s(%s)" % (rec["volume"], rec.get("issue", ""))
    if pages:
        cite += ", %s" % pages
    L.append("**出处**: %s" % cite)
    L.append("")
    if authors:
        L.append("**作者**: %s" % ", ".join(authors))
        L.append("")
    L.append("**DOI**: [%s](%s)" % (rec["doi"], rec["doi_url"]))
    if rec.get("oa_url") and rec.get("oa_status"):
        L.append("**开放获取**: %s — [OA 全文](%s)" % (rec["oa_status"], rec["oa_url"]))
    elif not rec.get("oa_status"):
        L.append("**开放获取**: 暂无 OA 版本（订阅论文，请通过 DOI 在中大图书馆内阅读）")
    else:
        L.append("**开放获取**: %s（无直接全文链接）" % rec["oa_status"])
    if rec.get("cited_by_count") is not None:
        L.append("**被引**: %s 次" % rec["cited_by_count"])
    if concepts:
        L.append("**主题标签**: %s" % " · ".join(concepts))
    if rec.get("keywords"):
        L.append("**关键词**: %s" % " · ".join(rec["keywords"]))
    L.append("")
    if rec.get("abstract"):
        L.append("## 摘要")
        L.append("")
        L.append(rec["abstract"])
        L.append("")
    if ft:
        L.append("## 全文（开放获取）")
        L.append("")
        if ft.get("license"):
            L.append("> 许可：%s · 提取来源：%s" % (ft["license"], ft.get("source", "")))
            L.append("")
        L.append(ft.get("text", ""))
        L.append("")
    L.append("## 访问")
    L.append("")
    L.append("- DOI: %s" % rec["doi_url"])
    if rec.get("openalex_url"):
        L.append("- OpenAlex: [%s](%s)" % (rec["openalex_url"], rec["openalex_url"]))
    if ft and ft.get("rel_path"):
        L.append("- 全文提取文本: [%s](%s)" % (ft["rel_path"], ft["rel_path"]))
    L.append("")
    return "\n".join(L)


def render_year_index(journal, year, recs):
    L = ["---", "title: %s" % yaml_quote("%s · %s" % (journal, year)), "---", ""]
    L.append("# %s · %s" % (journal, year))
    L.append("")
    L.append("共 %d 篇" % len(recs))
    L.append("")
    for r in recs:
        authors = ", ".join(a["name"] for a in r.get("authors", [])[:3])
        if len(r.get("authors", [])) > 3:
            authors += " et al."
        L.append("- [%s](%s) — %s" % (r["title"], doi_slug(r["doi"]) + ".md", authors))
    L.append("")
    L.append("[← 返回 %s](..)" % journal)
    L.append("")
    return "\n".join(L)


def render_journal_index(journal, year_counts):
    L = ["---", "title: %s" % yaml_quote(journal), "---", ""]
    L.append("# %s" % journal)
    L.append("")
    for year in sorted(year_counts, reverse=True):
        L.append("- [%s（%d 篇）](%s/)" % (year, year_counts[year], year))
    L.append("")
    L.append("[← 按期刊浏览](..)")
    L.append("")
    return "\n".join(L)


def render_papers_index(journals):
    """journals: OrderedDict journal -> stats dict（含年份范围）。"""
    L = ["---", "title: 按期刊浏览", "---", ""]
    L.append("# 按期刊浏览")
    L.append("")
    L.append("| 期刊 | 论文数 | 有摘要 | OA | 期刊列表 | 年份范围 |")
    L.append("|---|---|---|---|---|---|")
    for j, st in journals.items():
        years = sorted(st["years"])
        yrange = "%s–%s" % (years[0], years[-1]) if years else ""
        L.append("| [%s](%s/) | %d | %d | %d | %s | %s |" % (
            j, slugify(j), st["count"], st["abstract"], st["oa"],
            "FT50 · UTD24" if st.get("utd24") else "FT50", yrange))
    L.append("")
    return "\n".join(L)


SEARCH_HOME = """---
title: FT50 · OB 文献知识库
---

# FT50 · OB 文献知识库

收录 FT50 期刊中 OB/OBHR 方向的 8 本核心期刊（2021 年至今）：Academy of Management Journal、Academy of Management Review、Administrative Science Quarterly、Organization Science、Journal of Applied Psychology、Organizational Behavior and Human Decision Processes、Journal of Management、Personnel Psychology。

元数据与摘要全收录；OA 论文附全文提取文本；订阅论文通过 DOI 链接在校内图书馆阅读。

<div id="search-app">
<div class="mode-bar" id="pf-mode">
<button type="button" class="mode-btn active" data-mode="kw">关键词搜索</button>
<button type="button" class="mode-btn" data-mode="sem">语义搜索</button>
<button type="button" class="mode-btn" data-mode="mix">混合搜索</button>
</div>
<div class="search-bar">
<input id="pf-query" type="search" placeholder="输入关键词，回车搜索（如 employee voice）" autocomplete="off">
<button id="pf-go" type="button">搜索</button>
</div>
<div class="filter-bar">
<details class="fgroup" id="fg-journal">
<summary>期刊 <span class="fcount" id="fc-journal"></span></summary>
<div class="fopts" id="fo-journal"></div>
</details>
<details class="fgroup" id="fg-year">
<summary>年份 <span class="fcount" id="fc-year"></span></summary>
<div class="fopts" id="fo-year"></div>
</details>
<details class="fgroup" id="fg-oa">
<summary>开放获取 <span class="fcount" id="fc-oa"></span></summary>
<div class="fopts" id="fo-oa"></div>
</details>
<details class="fgroup" id="fg-topic">
<summary>研究主题 <span class="fcount" id="fc-topic"></span></summary>
<div class="fopts" id="fo-topic"></div>
</details>
<div class="fgroup">
<label for="pf-extra">作者 / 关键词（附加检索词）</label>
<input id="pf-extra" type="search" placeholder="如 Sherf 或 employee voice" autocomplete="off">
</div>
<div class="fgroup">
<label for="pf-sort">排序</label>
<select id="pf-sort">
<option value="">相关性（默认）</option>
<option value="date:desc">发表时间：最新优先</option>
<option value="date:asc">发表时间：最早优先</option>
<option value="cited_by:desc">被引次数：从高到低</option>
</select>
</div>
<button id="pf-clear" type="button">清空筛选</button>
</div>
<div class="status" id="pf-status"></div>
<div class="results" id="pf-results"></div>
<button id="pf-more" type="button" hidden>加载更多</button>
<p class="cite-note" id="pf-note"></p>
</div>

<script>window.KB = { base: "{{ '/' | relative_url }}", pagefindJs: "{{ '/pagefind/pagefind.js' | relative_url }}", dataUrl: "{{ '/site-data.json' | relative_url }}" };</script>
<script src="{{ '/search.js' | relative_url }}"></script>

## 期刊一览

{stats_table}

## 使用说明

- **关键词搜索**：覆盖标题、摘要、主题标签、作者、关键词（OA 论文另含全文），支持组合筛选与排序。
- **语义搜索**：用自然语言描述研究问题（如「生成式AI如何影响员工创造力？」），按语义相似度找论文；首次使用需在浏览器加载约 23MB 的小模型（之后有缓存）。相似度分数为语义相关性，**不代表论文质量**。
- **混合搜索**：关键词匹配与语义匹配结果合并排序（标注双命中）。
- **高级筛选**：期刊、年份区间、开放获取状态、研究主题可组合筛选；作者/关键词作为附加检索词。
- **排序**：相关性 / 发表时间 / 被引次数（被引数为 OpenAlex 采集快照，非实时数据）。
- **研究主题地图**：[查看主题聚类、趋势与关联](topics.html)。
- **分类浏览**：[按期刊浏览](papers/)，再按年份、论文逐层进入。
- **全文获取**：OA 论文直接打开全文链接；订阅论文点击 DOI，在中大图书馆（校内 IP/VPN）内在线阅读或下载。

*数据来源：Crossref + OpenAlex。更新方式：运行 `scripts/collect_metadata.py --all` 与 `scripts/build_kb.py`。*
"""


def main():
    if not PAPERS_PATH.exists():
        print("未找到 %s，请先运行 collect_metadata.py" % PAPERS_PATH)
        sys.exit(1)
    rows = [json.loads(l) for l in open(PAPERS_PATH, encoding="utf-8") if l.strip()]

    # 清空旧生成结果（md 与 html 都清，避免剔除论文留下死页面）
    if PAPERS_DIR.exists():
        for f in PAPERS_DIR.rglob("*.md"):
            f.unlink()
        for f in PAPERS_DIR.rglob("*.html"):
            f.unlink()

    # 1) 单篇论文
    ft_ready = {}
    if FULLTEXT_MANIFEST.exists():
        manifest = json.loads(FULLTEXT_MANIFEST.read_text(encoding="utf-8"))
        for doi, m in manifest.items():
            txt_path = ROOT / m["path"]
            if txt_path.exists():
                m["text"] = txt_path.read_text(encoding="utf-8")
                ft_ready[doi] = m

    # 期刊列表归属（UTD24 / 仅 FT50）
    utd_map = {}
    cfg_path = ROOT / "config" / "journals.json"
    if cfg_path.exists():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        utd_map = {j["name"]: bool(j.get("utd24")) for j in cfg.get("journals", [])}

    n = 0
    grouped = OrderedDict()   # journal -> year -> [recs]
    for rec in rows:
        jslug = slugify(rec["journal"])
        year = rec["year"] or "unknown"
        out_dir = PAPERS_DIR / jslug / str(year)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / ("%s.md" % doi_slug(rec["doi"]))
        ft = ft_ready.get(rec["doi"])
        if ft:
            ft["rel_path"] = os.path.relpath(ROOT / ft["path"], out_dir)
        out_path.write_text(render_paper(rec, ft_ready, utd_map.get(rec["journal"], False)), encoding="utf-8")
        grouped.setdefault(rec["journal"], OrderedDict()).setdefault(year, []).append(rec)
        n += 1
    print("已生成 %d 篇论文 markdown（含全文嵌入 %d 篇）" % (n, len(ft_ready)))

    # 2) 三级索引
    journals_stats = OrderedDict()
    for journal, years in grouped.items():
        jslug = slugify(journal)
        year_counts = {y: len(rs) for y, rs in years.items()}
        (PAPERS_DIR / jslug / "index.md").write_text(
            render_journal_index(journal, year_counts), encoding="utf-8")
        for year, recs in years.items():
            (PAPERS_DIR / jslug / str(year) / "index.md").write_text(
                render_year_index(journal, year, recs), encoding="utf-8")
        journals_stats[journal] = {
            "count": sum(year_counts.values()),
            "abstract": sum(1 for rs in years.values() for r in rs if r["abstract"]),
            "oa": sum(1 for rs in years.values() for r in rs if r["oa_is_oa"]),
            "years": list(years.keys()),
            "utd24": utd_map.get(journal, False),
        }
    (PAPERS_DIR / "index.md").write_text(render_papers_index(journals_stats), encoding="utf-8")

    # 3) 搜索首页（含期刊统计表）
    lines = []
    lines.append("| 期刊 | 论文数 | 有摘要 | OA | 期刊列表 |")
    lines.append("|---|---|---|---|---|")
    for j, st in journals_stats.items():
        lines.append("| [%s](papers/%s/) | %d | %d | %d | %s |" % (
            j, slugify(j), st["count"], st["abstract"], st["oa"],
            "FT50 · UTD24" if st.get("utd24") else "FT50"))
    lines.append("| **合计** | **%d** | **%d** | **%d** | 其中 UTD24 **%d** 篇 |" % (
        sum(s["count"] for s in journals_stats.values()),
        sum(s["abstract"] for s in journals_stats.values()),
        sum(s["oa"] for s in journals_stats.values()),
        sum(s["count"] for s in journals_stats.values() if s.get("utd24"))))
    home = SEARCH_HOME.replace("{stats_table}", "\n".join(lines))
    home = home.replace("{generated_at}", time.strftime("%Y-%m-%d %H:%M"))
    (ROOT / "index.md").write_text(home, encoding="utf-8")

    # 4) 站点数据（供搜索界面加载筛选选项）
    from collections import Counter
    topic_counts = Counter()
    for r in rows:
        for t in clean_concepts(r):
            topic_counts[t] += 1
    site_data = {
        "journals": [
            {"name": j, "slug": slugify(j), "count": st["count"], "utd24": st.get("utd24")}
            for j, st in journals_stats.items()
        ],
        "years": sorted({str(r["year"]) for r in rows if r.get("year")}),
        "topics": [{"name": t, "count": c} for t, c in topic_counts.most_common(60)],
        "cited_note": "被引次数来源：OpenAlex，采集快照（2026-12），非实时数据。",
    }
    (ROOT / "site-data.json").write_text(
        json.dumps(site_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # 5) 论文简表（无关键词时的浏览/筛选路径，前端客户端过滤与排序）
    index_records = []
    for r in rows:
        authors = [a.get("name", "") for a in r.get("authors", []) if a.get("name")]
        jslug = slugify(r["journal"])
        year = str(r["year"] or "unknown")
        dstr = "%04d-%02d-%02d" % (r["year"] or 0, r["month"] or 1, r["day"] or 1)
        index_records.append({
            "u": "/papers/%s/%s/%s.html" % (jslug, year, doi_slug(r["doi"])),
            "t": r["title"],
            "a": ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else ""),
            "j": r["journal"],
            "y": year,
            "d": dstr,
            "oa": r.get("oa_status") or "closed",
            "doi": r["doi"],
            "c": r.get("cited_by_count"),
            "top": clean_concepts(r)[:6],
            "abs": (r.get("abstract") or "")[:400],
        })
    (ROOT / "papers-index.json").write_text(
        json.dumps(index_records, ensure_ascii=False), encoding="utf-8")
    print("索引与搜索首页已生成")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
