#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
静态站点生成器：把知识库 md 转成 HTML（经典 Pages 直出模式用）
- 处理本项目受控的 markdown 子集（标题/段落/列表/表格/引用/链接/加粗/代码）
- 原始 HTML（搜索框脚本）直通
- 链接自动 .md → .html；liquid 的 relative_url 替换为 baseurl 绝对路径
用法: python build_site.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASEURL = "/ft50-ob-kb"  # GitHub Pages 子路径
SKIP_DIRS = {"data", "scripts", "config", "fulltext", ".git", ".github", ".deps", ".tools"}
SKIP_NAMES = {"README.md", "_config.yml"}


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rewrite_href(h):
    if h.endswith(".md"):
        return h[:-3] + ".html"
    return h


def inline(s):
    s = esc(s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
               lambda m: '<a href="%s">%s</a>' % (rewrite_href(m.group(2)), m.group(1)), s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    return s


def parse_frontmatter(lines):
    """解析 YAML frontmatter 为 dict（仅本项目的受控字段）。"""
    fm = {}
    idx = 1
    try:
        idx = lines.index("---", 1)
    except ValueError:
        idx = 1
    for line in lines[1:idx]:
        m = re.match(r'^(\w+):\s*(.*)$', line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if val.startswith("[") and val.endswith("]"):
            try:
                fm[key] = json.loads(val)
            except Exception:
                fm[key] = []
        elif val in ("true", "false"):
            fm[key] = val == "true"
        elif len(val) >= 2 and val[0] == '"' and val[-1] == '"':
            fm[key] = val[1:-1]
        else:
            fm[key] = val
    return fm, idx


def pagefind_attrs(fm):
    """生成 Pagefind 筛选/排序/元数据隐藏属性块。"""
    spans = []
    if fm.get("journal"):
        spans.append('<span data-pagefind-filter="journal">%s</span>' % esc(fm["journal"]))
    if fm.get("year"):
        spans.append('<span data-pagefind-filter="year">%s</span>' % str(fm["year"]))
    oa = fm.get("oa_status") or ""
    spans.append('<span data-pagefind-filter="oa">%s</span>' % ("oa" if oa and oa != "closed" else "closed"))
    if fm.get("utd24"):
        spans.append('<span data-pagefind-filter="utd24">utd24</span>')
    for c in fm.get("concepts") or []:
        if c:
            spans.append('<span data-pagefind-filter="topic">%s</span>' % esc(c))
    for a in fm.get("authors") or []:
        if a:
            spans.append('<span data-pagefind-filter="author">%s</span>' % esc(a))
    for k in fm.get("keywords") or []:
        if k:
            spans.append('<span data-pagefind-filter="keyword">%s</span>' % esc(k))
    # 排序
    if fm.get("year"):
        d = "%04d-%02d-%02d" % (int(fm["year"]), int(fm.get("month") or 1), int(fm.get("day") or 1))
        spans.append('<span data-pagefind-sort="date:%s"></span>' % d)
    if fm.get("cited_by") is not None:
        spans.append('<span data-pagefind-sort="cited_by:%s"></span>' % int(fm["cited_by"]))
    # 元数据（结果卡片展示用）
    authors = fm.get("authors") or []
    meta_authors = ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else "")
    spans.append('<span data-pagefind-meta="authors:%s"></span>' % esc(meta_authors))
    spans.append('<span data-pagefind-meta="journal:%s"></span>' % esc(fm.get("journal") or ""))
    spans.append('<span data-pagefind-meta="year:%s"></span>' % str(fm.get("year") or ""))
    spans.append('<span data-pagefind-meta="oa:%s"></span>' % (oa or "closed"))
    spans.append('<span data-pagefind-meta="doi:%s"></span>' % esc(fm.get("doi") or ""))
    spans.append('<span data-pagefind-meta="cited:%s"></span>' % str(fm.get("cited_by") if fm.get("cited_by") is not None else ""))
    topics = " · ".join(fm.get("concepts") or [])
    spans.append('<span data-pagefind-meta="topics:%s"></span>' % esc(topics))
    if not spans:
        return ""
    return '<div class="pf-attrs" hidden>%s</div>' % "".join(spans)


def md_to_html(text):
    title = None
    fm = {}
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        fm, idx = parse_frontmatter(lines)
        title = fm.get("title")
        lines = lines[idx + 1:]

    # liquid relative_url → 绝对路径
    text2 = "\n".join(lines)
    text2 = re.sub(r"\{\{\s*'([^']+)'\s*\|\s*relative_url\s*\}\}",
                   lambda m: BASEURL + m.group(1), text2)
    L = text2.split("\n")

    out = []
    raw_until = None
    i = 0
    while i < len(L):
        line = L[i]
        st = line.strip()
        if raw_until:
            out.append(line)
            if raw_until in line:
                raw_until = None
            i += 1
            continue
        if st.startswith("<"):
            # 原始 HTML 直通；多行标签跟踪结束标记
            out.append(line)
            for tag, closer in (("<script", "</script>"), ("<div", "</div>"),
                                ("<select", "</select>"), ("<details", "</details>")):
                if st.startswith(tag) and closer not in line:
                    raw_until = closer
                    break
            i += 1
            continue
        if not st:
            i += 1
            continue
        if st.startswith("### "):
            out.append("<h3>%s</h3>" % inline(st[4:]))
            i += 1
            continue
        if st.startswith("## "):
            out.append("<h2>%s</h2>" % inline(st[3:]))
            i += 1
            continue
        if st.startswith("# "):
            out.append("<h1>%s</h1>" % inline(st[2:]))
            i += 1
            continue
        if st.startswith("|") and i + 1 < len(L) and re.match(r"^\s*\|[\s:\-|]+\|\s*$", L[i + 1]):
            header = [c.strip() for c in st.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(L) and L[i].strip().startswith("|"):
                rows.append([c.strip() for c in L[i].strip().strip("|").split("|")])
                i += 1
            out.append("<table><thead><tr>%s</tr></thead><tbody>" %
                       "".join("<th>%s</th>" % inline(c) for c in header))
            for r in rows:
                out.append("<tr>%s</tr>" % "".join("<td>%s</td>" % inline(c) for c in r))
            out.append("</tbody></table>")
            continue
        if st.startswith("- "):
            items = []
            while i < len(L) and L[i].strip().startswith("- "):
                items.append("<li>%s</li>" % inline(L[i].strip()[2:]))
                i += 1
            out.append("<ul>%s</ul>" % "".join(items))
            continue
        if st.startswith("> "):
            q = []
            while i < len(L) and L[i].strip().startswith("> "):
                q.append(inline(L[i].strip()[2:]))
                i += 1
            out.append("<blockquote>%s</blockquote>" % "<br>".join(q))
            continue
        # 段落
        para = [inline(st)]
        i += 1
        while (i < len(L) and L[i].strip()
               and not L[i].strip().startswith(("#", "-", "|", ">", "<"))):
            para.append(inline(L[i].strip()))
            i += 1
        out.append("<p>%s</p>" % "<br>".join(para))

    body = "\n".join(out)
    t = esc(title) if title else "FT50 · OB 文献知识库"
    attrs = pagefind_attrs(fm) if fm.get("journal") else ""
    return ('<!DOCTYPE html>\n<html lang="zh">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<title>%s | FT50 · OB 文献知识库</title>\n'
            '<link rel="stylesheet" href="%s/style.css">\n</head>\n<body>\n'
            '<p class="crumbs"><a href="%s/">← FT50 · OB 文献知识库</a></p>\n'
            '%s\n%s\n</body>\n</html>\n' % (t, BASEURL, BASEURL, attrs, body))


def main():
    files = [ROOT / "index.md"]
    papers = ROOT / "papers"
    if papers.exists():
        files += sorted(papers.rglob("*.md"))
    n = 0
    for f in files:
        if f.name in SKIP_NAMES:
            continue
        html = md_to_html(f.read_text(encoding="utf-8"))
        f.with_suffix(".html").write_text(html, encoding="utf-8")
        n += 1
    print("已生成 %d 个 HTML 文件" % n)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
