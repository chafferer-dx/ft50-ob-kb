#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
静态站点生成器：把知识库 md 转成 HTML（经典 Pages 直出模式用）
- 处理本项目受控的 markdown 子集（标题/段落/列表/表格/引用/链接/加粗/代码）
- 原始 HTML（搜索框脚本）直通
- 链接自动 .md → .html；liquid 的 relative_url 替换为 baseurl 绝对路径
用法: python build_site.py
"""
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


def md_to_html(text):
    title = None
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        idx = 1
        try:
            idx = lines.index("---", 1)
        except ValueError:
            idx = 1
        fm = "\n".join(lines[1:idx])
        m = re.search(r'^title:\s*"?(.*?)"?\s*$', fm, re.M)
        if m:
            title = m.group(1)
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
        if st.startswith("<script"):
            out.append(line)
            if "</script>" not in line:
                raw_until = "</script>"
            i += 1
            continue
        if st.startswith("<div"):
            out.append(line)
            if "</div>" not in line:
                raw_until = "</div>"
            i += 1
            continue
        if st.startswith("<link") or st.startswith("<!--"):
            out.append(line)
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
    return ('<!DOCTYPE html>\n<html lang="zh">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<title>%s | FT50 · OB 文献知识库</title>\n'
            '<link rel="stylesheet" href="%s/style.css">\n</head>\n<body>\n'
            '<p class="crumbs"><a href="%s/">← FT50 · OB 文献知识库</a></p>\n'
            '%s\n</body>\n</html>\n' % (t, BASEURL, BASEURL, body))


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
