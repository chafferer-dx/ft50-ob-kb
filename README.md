# FT50 · OB 文献知识库

收录 FT50（Financial Times 50）期刊中 OB/OBHR 方向的 8 本核心期刊，**2021 年至今**的论文文献，
以 GitHub 知识库形式组织，支持**关键词全文搜索**（GitHub Pages + Pagefind）与**分类浏览**（期刊 → 年份 → 论文）。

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

# 2. 生成知识库 markdown
python scripts/build_kb.py

# 3. 提交推送 → GitHub Actions 自动构建 Pages + Pagefind 索引
git add -A && git commit -m "update kb" && git push
```

搜索入口即仓库的 GitHub Pages 首页。订阅论文全文：点论文页的 DOI 链接，
在校园网（或学校 VPN）内打开即可在线阅读/下载。

## 增量更新

- 手动：`python scripts/collect_metadata.py --all --from-date <上次更新日期>` 后重新 build、push。
- 自动：可在 GitHub Actions 加定时任务，或在本机用 DSH 定时任务每月触发一次。

## 数据来源与许可

- 元数据/摘要：[Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)、
  [OpenAlex API](https://docs.openalex.org/)（均为免费学术 API）。
- 全文：仅收录 Open Access 论文（以 OpenAlex/Unpaywall 的 OA 判定为准），
  且只保存**提取后的文本**，不保存出版社 PDF。
- 订阅论文不入库全文，避免版权问题。
