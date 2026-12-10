---
title: FT50 · OB 文献知识库
---

<link href="{{ '/pagefind/pagefind-ui.css' | relative_url }}" rel="stylesheet">
<script src="{{ '/pagefind/pagefind-ui.js' | relative_url }}"></script>

# FT50 · OB 文献知识库

收录 FT50 期刊中 OB/OBHR 方向的 8 本核心期刊（2021 年至今）：
Academy of Management Journal、Academy of Management Review、Administrative Science Quarterly、
Organization Science、Journal of Applied Psychology、Organizational Behavior and Human Decision
Processes、Journal of Management、Personnel Psychology。

元数据与摘要全收录；OA 论文附全文提取文本；订阅论文通过 DOI 链接在校内图书馆阅读。

<div id="search"></div>
<script>
window.addEventListener('DOMContentLoaded', function () {
    new PagefindUI({
        element: "#search",
        showSubResults: true,
        bundlePath: "{{ '/pagefind/' | relative_url }}",
        processResult: function (result) {
            // GitHub Pages 子路径规范化：消灭所有历史索引/缓存产生的错误链接变体
            var normalize = function (u) {
                if (u && typeof u === "string" && u.charAt(0) === "/") {
                    u = u.replace(/\/ft50-ob-kb\/pagefind\//, "/ft50-ob-kb/");
                    u = u.replace(/\/ft50-ob-kb\/ft50-ob-kb\//, "/ft50-ob-kb/");
                    if (u.indexOf("/ft50-ob-kb/") !== 0) {
                        u = "/ft50-ob-kb" + u;
                    }
                }
                return u;
            };
            if (result.url) { result.url = normalize(result.url); }
            if (result.raw_url) { result.raw_url = normalize(result.raw_url); }
            if (result.sub_results) {
                result.sub_results.forEach(function (sr) {
                    if (sr.url) { sr.url = normalize(sr.url); }
                });
            }
            return result;
        }
    });
});
</script>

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

- **关键词搜索**：上方搜索框，覆盖标题、摘要、主题标签、作者、关键词（OA 论文另含全文）。
- **分类浏览**：[按期刊浏览](papers/)，再按年份、论文逐层进入。
- **全文获取**：OA 论文直接打开全文链接；订阅论文点击 DOI，在中大图书馆（校内 IP/VPN）内在线阅读或下载。

*数据来源：Crossref + OpenAlex。更新方式：运行 `scripts/collect_metadata.py --all` 与 `scripts/build_kb.py`。*
