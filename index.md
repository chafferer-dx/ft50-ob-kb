---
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

| 期刊 | 论文数 | 有摘要 | OA | 期刊列表 |
|---|---|---|---|---|
| [Academy of Management Journal](papers/academy-of-management-journal/) | 431 | 412 | 158 | FT50 · UTD24 |
| [Academy of Management Review](papers/academy-of-management-review/) | 371 | 246 | 117 | FT50 · UTD24 |
| [Administrative Science Quarterly](papers/administrative-science-quarterly/) | 326 | 155 | 111 | FT50 · UTD24 |
| [Organization Science](papers/organization-science/) | 674 | 631 | 296 | FT50 · UTD24 |
| [Journal of Applied Psychology](papers/journal-of-applied-psychology/) | 677 | 671 | 221 | FT50 · UTD24 |
| [Organizational Behavior and Human Decision Processes](papers/organizational-behavior-and-human-decision-processes/) | 316 | 60 | 116 | FT50 |
| [Journal of Management](papers/journal-of-management/) | 576 | 566 | 315 | FT50 |
| [Personnel Psychology](papers/personnel-psychology/) | 303 | 187 | 137 | FT50 |
| **合计** | **3674** | **2928** | **1471** | 其中 UTD24 **2479** 篇 |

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
