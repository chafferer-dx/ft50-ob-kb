# FT50 · OB 文献知识库

收录 FT50（Financial Times 50）期刊中 OB/OBHR 方向的 8 本核心期刊，**2021 年至今**的论文文献，
以 GitHub 知识库形式组织，支持**关键词/语义/混合检索**（多维筛选与排序）、**研究主题地图**（k=16 聚类）
与**分类浏览**（期刊 → 年份 → 论文），全程静态部署（GitHub Pages + Pagefind + 浏览器端 MiniLM 向量）。

## 收录期刊

| 期刊 | ISSN |
|---|---|
| Academy of Management Journal | 0001-4273 |
| Academy of Management Review | 0363-7425 |
| Administrative Science Quarterly | 0001-8392 |
| Organization Science | 1047-7039 |
| Journal of Applied Psychology | 0021-9010 |
| Organizational Behavior and Human Decision Processes | 0749-5978 |
| Journal of Management | 0149-2063 |
| Personnel Psychology | 0031-5826 |

> 可在 `config/journals.json` 中增删期刊（如 Organization Studies、Journal of Management Studies），
> 将对应条目 `include` 改为 `true` 即可。

## 数据分层（公开仓库合规设计）

| 层级 | 内容 | 来源 |
|---|---|---|
| 元数据 + 摘要 | 全部论文 | Crossref + OpenAlex（免费 API，无需爬期刊官网） |
| 全文提取文本 | 仅 OA（Open Access）论文 | 后续 `scripts/fetch_fulltext.py` |
| 订阅论文 | 存 DOI 链接，点击后经学校图书馆权限阅读 | — |

## 目录结构

```
papers/<期刊>/<年份>/<doi>.md   每篇论文一个文件（YAML frontmatter + 摘要 + 链接）
papers/index.md                 按期刊浏览
index.md                        搜索首页（Pagefind UI）
data/papers.jsonl               机器可读的合并数据
fulltext/                       OA 论文全文提取文本（可选模块）
scripts/                        采集与生成脚本
.github/workflows/              GitHub Pages 自动构建 + Pagefind 索引
```

## 使用方式

```bash
# 1. 采集元数据（增量：已有数据按 DOI 合并更新）
python scripts/collect_metadata.py --all

# 2. 补摘要 + 抓 OA 全文（可选但推荐）
python scripts/enrich_abstracts.py --all --recent
python scripts/fetch_fulltext.py --all

# 3. 生成知识库 markdown + 静态 HTML + 搜索索引
python scripts/build_kb.py
python scripts/build_site.py
python scripts/_install_pagefind.py   # 首次运行
.tools/pagefind.exe --site .          # 生成 pagefind/ 索引

# 4. 提交推送 → GitHub 经典 Pages 直出（无需构建）
git add -A && git commit -m "update kb" && git push
```

> 也可以直接 `python scripts/update.py` 完成 1–3 的采集与建库步骤，再手动跑
> pagefind 与 git push。

搜索入口即仓库的 GitHub Pages 首页（[chafferer-dx.github.io/ft50-ob-kb](https://chafferer-dx.github.io/ft50-ob-kb/)）。
订阅论文全文：点论文页的 DOI 链接，在校园网（或学校 VPN）内打开即可在线阅读/下载。

> 附：`.github/workflows/deploy-pages.yml` 为可选的 GitHub Actions 自动部署方案
> （每月自动拉新 + Jekyll + Pagefind），启用前需先 `gh auth refresh -h github.com -s workflow` 补
> workflow 权限，并删除根目录的 `.nojekyll`、把 Pages 构建方式改为 Actions。

## 增量更新

- 手动：`python scripts/update.py` + 本地 pagefind + push（见上）。
- 自动（可选）：启用 GitHub Actions 工作流后每月 1 日自动拉新并部署（见上附注）。

## 数据来源与许可

- 元数据/摘要：[Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)、
  [OpenAlex API](https://docs.openalex.org/)（均为免费学术 API）。
- 全文：仅收录 Open Access 论文（以 OpenAlex/Unpaywall 的 OA 判定为准），
  且只保存**提取后的文本**，不保存出版社 PDF。
- 订阅论文不入库全文，避免版权问题。
