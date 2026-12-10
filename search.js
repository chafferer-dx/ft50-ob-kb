/* FT50 OB 知识库 · 高级检索界面（Pagefind JS API）
   筛选：期刊 / 年份区间 / OA 状态 / 研究主题（可组合）；作者/关键词作为附加检索词
   排序：相关性 / 日期升降 / 被引降序；分页加载；关键词高亮；摘要展开收起 */
(function () {
    "use strict";
    var KB = window.KB || { base: "", pagefindJs: "/pagefind/pagefind.js", dataUrl: "/site-data.json" };
    var BASE = KB.base.replace(/\/$/, "");
    var pagefind, SITE, PAPERS = null;

    var PAGE_SIZE = 10;
    var state = {
        q: "",
        extra: "",
        journals: [],
        topic: [],
        oa: "",
        y1: "",
        y2: "",
        sort: "",
        loaded: 0,
        all: []
    };

    function $(id) { return document.getElementById(id); }

    function norm(u) {
        if (!u) return u;
        if (/^(https?:)?\/\//.test(u)) return u;
        if (u.charAt(0) === "/") {
            if (BASE && u.indexOf(BASE + "/") !== 0) return BASE + u;
            return u;
        }
        return u;
    }

    function esc(s) {
        return String(s == null ? "" : s)
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }

    /* ---------- 筛选面板构建 ---------- */
    function buildFilters() {
        var j = $("fo-journal");
        SITE.journals.forEach(function (x) {
            var lab = document.createElement("label");
            lab.className = "fopt";
            lab.innerHTML = '<input type="checkbox" value="' + esc(x.name) + '"> ' +
                esc(x.name) + ' <span class="fopt-count">' + x.count + "</span>" +
                (x.utd24 ? ' <span class="badge badge-utd">UTD24</span>' : "");
            j.appendChild(lab);
        });
        // 年份区间
        var y = $("fo-year");
        y.innerHTML = '<div class="fopt"><label>从 <select id="pf-y1"><option value="">不限</option></select></label></div>' +
            '<div class="fopt"><label>到 <select id="pf-y2"><option value="">不限</option></select></label></div>';
        SITE.years.forEach(function (yr) {
            $("pf-y1").innerHTML += '<option value="' + yr + '">' + yr + "</option>";
            $("pf-y2").innerHTML += '<option value="' + yr + '">' + yr + "</option>";
        });
        // OA
        var o = $("fo-oa");
        o.innerHTML = '<label class="fopt"><input type="radio" name="pf-oa" value=""> 全部</label>' +
            '<label class="fopt"><input type="radio" name="pf-oa" value="oa"> 仅 OA（开放获取）</label>' +
            '<label class="fopt"><input type="radio" name="pf-oa" value="closed"> 非 OA</label>';
        // 主题（top 30）
        var t = $("fo-topic");
        SITE.topics.slice(0, 30).forEach(function (x) {
            var lab = document.createElement("label");
            lab.className = "fopt";
            lab.innerHTML = '<input type="checkbox" value="' + esc(x.name) + '"> ' +
                esc(x.name) + ' <span class="fopt-count">' + x.count + "</span>";
            t.appendChild(lab);
        });
    }

    function readState() {
        state.journals = Array.prototype.map.call(
            document.querySelectorAll('#fo-journal input:checked'), function (x) { return x.value; });
        state.topic = Array.prototype.map.call(
            document.querySelectorAll('#fo-topic input:checked'), function (x) { return x.value; });
        var oa = document.querySelector('input[name="pf-oa"]:checked');
        state.oa = oa ? oa.value : "";
        state.y1 = $("pf-y1").value;
        state.y2 = $("pf-y2").value;
        state.sort = $("pf-sort").value;
        state.extra = $("pf-extra").value.trim();
        updateCounts();
    }

    function updateCounts() {
        var cj = state.journals.length, ct = state.topic.length;
        var cy = (state.y1 || state.y2) ? 1 : 0, co = state.oa ? 1 : 0;
        $("fc-journal").textContent = cj ? "(" + cj + ")" : "";
        $("fc-topic").textContent = ct ? "(" + ct + ")" : "";
        $("fc-year").textContent = cy ? "(" + (state.y1 || "…") + "–" + (state.y2 || "…") + ")" : "";
        $("fc-oa").textContent = co ? "(已选)" : "";
    }

    function buildQueryAndFilters() {
        var term = (state.q + " " + state.extra).trim();
        var filters = {};
        if (state.journals.length) filters.journal = state.journals;
        if (state.topic.length) filters.topic = state.topic;
        if (state.oa) filters.oa = [state.oa];
        if (state.y1 || state.y2) {
            var lo = state.y1 || SITE.years[0], hi = state.y2 || SITE.years[SITE.years.length - 1];
            var ys = [];
            SITE.years.forEach(function (yr) {
                if (yr >= lo && yr <= hi) ys.push(yr);
            });
            filters.year = ys;
        }
        var sort = {};
        if (state.sort) {
            var p = state.sort.split(":");
            sort[p[0]] = p[1];
        }
        return { term: term, filters: filters, sort: sort };
    }

    /* ---------- 检索与渲染 ---------- */
    function cardFromObj(o, excerptHtml) {
        var el = document.createElement("div");
        el.className = "pf-card";
        var oaBadge = (!o.oa || o.oa === "closed")
            ? '<span class="badge badge-closed">非OA</span>'
            : '<span class="badge badge-oa">OA · ' + esc(o.oa) + "</span>";
        var topics = (o.top || []).slice(0, 4).map(function (t) {
            return '<button class="chip" data-topic="' + esc(t) + '" type="button">' + esc(t) + "</button>";
        }).join("");
        var cited = (o.c !== null && o.c !== undefined && o.c !== "")
            ? '<span class="pf-cited">被引 ' + esc(o.c) + "</span>" : "";
        var doi = o.doi ? '<a class="pf-doi" href="https://doi.org/' + esc(o.doi) + '" target="_blank" rel="noopener">DOI: ' + esc(o.doi) + "</a>" : "";
        var expandId = "pf-exp-" + Math.random().toString(36).slice(2);
        el.innerHTML =
            '<h3 class="pf-title"><a href="' + esc(norm(o.u || o.url)) + '">' + esc(o.t || o.title) + "</a></h3>" +
            '<div class="pf-meta">' + esc(o.a || o.authors || "") +
            ' <span class="pf-journal">' + esc(o.j || o.journal || "") + " · " + esc(o.y || o.year || "") + "</span></div>" +
            '<div class="pf-badges">' + oaBadge + " " + cited + " " + doi + "</div>" +
            (topics ? '<div class="pf-topics">' + topics + "</div>" : "") +
            '<div class="pf-excerpt">' + (excerptHtml || "") + "</div>" +
            (o.abs
                ? '<button class="pf-expand" type="button" data-target="' + expandId + '">展开摘要</button>' +
                  '<div class="pf-full" id="' + expandId + '" hidden>' + esc(o.abs) + "</div>"
                : "");
        return el;
    }

    async function renderSlice(start, append) {
        if (!append) { $("pf-results").innerHTML = ""; state.loaded = 0; }
        var items = state.all.slice(start, start + PAGE_SIZE);
        for (var i = 0; i < items.length; i++) {
            var it = items[i];
            if (it.data) { // pagefind 结果
                var d = await it.data();
                $("pf-results").appendChild(cardFromObj({
                    u: d.url, t: d.meta && d.meta.title, a: d.meta && d.meta.authors,
                    j: d.meta && d.meta.journal, y: d.meta && d.meta.year,
                    oa: d.meta && d.meta.oa, doi: d.meta && d.meta.doi,
                    c: d.meta && d.meta.cited, top: ((d.meta && d.meta.topics) || "").split(" · ").filter(Boolean)
                }, d.excerpt || ""));
            } else { // 浏览模式记录
                $("pf-results").appendChild(cardFromObj(it,
                    esc((it.abs || "").slice(0, 180)) + (it.abs && it.abs.length > 180 ? "…" : "")));
            }
        }
        state.loaded = start + items.length;
        $("pf-more").hidden = state.loaded >= state.all.length;
    }

    async function run() {
        readState();
        var spec = buildQueryAndFilters();
        var status = $("pf-status");
        if (!spec.term && !Object.keys(spec.filters).length) {
            status.textContent = "输入关键词开始搜索，或展开上方筛选条件浏览。";
            $("pf-results").innerHTML = "";
            $("pf-more").hidden = true;
            return;
        }
        // 浏览模式：无关键词，仅筛选（客户端过滤 papers-index.json）
        if (!spec.term) {
            status.textContent = "筛选浏览中…";
            try {
                if (!PAPERS) {
                    var resp = await fetch(KB.base.replace(/\/$/, "") + "/papers-index.json", { cache: "no-cache" });
                    PAPERS = await resp.json();
                }
                var items = filterPapers(spec.filters);
                sortPapers(items, spec.sort);
                state.all = items;
                status.innerHTML = "共 <strong>" + items.length + "</strong> 条结果（浏览模式：默认按最新排序）";
                await renderSlice(0, false);
            } catch (e) {
                status.textContent = "浏览失败：" + e;
            }
            return;
        }
        status.textContent = "检索中…";
        try {
            var search = await pagefind.search(spec.term, { filters: spec.filters, sort: spec.sort });
            state.all = search.results || [];
            var n = state.all.length;
            status.innerHTML = "共 <strong>" + n + "</strong> 条结果" +
                (spec.sort.cited_by ? ' <span class="pf-sortnote">（被引数为 OpenAlex 采集快照，非实时）</span>' : "");
            await renderSlice(0, false);
        } catch (e) {
            status.textContent = "检索失败：" + e;
        }
    }

    function filterPapers(filters) {
        var y1 = state.y1, y2 = state.y2;
        var out = PAPERS.filter(function (p) {
            if (filters.journal && filters.journal.indexOf(p.j) === -1) return false;
            if (filters.oa && filters.oa.length === 1) {
                var wantOa = filters.oa[0] === "oa";
                var isOa = p.oa && p.oa !== "closed";
                if (wantOa !== isOa) return false;
            }
            if (filters.topic && filters.topic.length) {
                var hit = false;
                for (var i = 0; i < filters.topic.length; i++) {
                    if (p.top.indexOf(filters.topic[i]) !== -1) { hit = true; break; }
                }
                if (!hit) return false;
            }
            if (y1 && p.y < y1) return false;
            if (y2 && p.y > y2) return false;
            return true;
        });
        return out;
    }

    function sortPapers(items, sort) {
        if (sort.date) {
            items.sort(function (a, b) {
                var cmp = a.d < b.d ? -1 : (a.d > b.d ? 1 : 0);
                return sort.date === "asc" ? cmp : -cmp;
            });
        } else if (sort.cited_by) {
            items.sort(function (a, b) {
                var ca = a.c === null || a.c === undefined ? -1 : a.c;
                var cb = b.c === null || b.c === undefined ? -1 : b.c;
                return sort.cited_by === "asc" ? ca - cb : cb - ca;
            });
        } else {
            items.sort(function (a, b) { return a.d < b.d ? 1 : (a.d > b.d ? -1 : 0); });
        }
    }

    function clearAll() {
        $("pf-query").value = "";
        $("pf-extra").value = "";
        $("pf-sort").value = "";
        $("pf-y1").value = "";
        $("pf-y2").value = "";
        document.querySelectorAll('#fo-journal input, #fo-topic input').forEach(function (x) { x.checked = false; });
        var all = document.querySelector('input[name="pf-oa"][value=""]');
        if (all) all.checked = true;
        state.q = "";
        run();
    }

    /* ---------- 初始化 ---------- */
    async function init() {
        pagefind = await import(KB.pagefindJs);
        await pagefind.options({ baseUrl: KB.base });
        await pagefind.init();
        var resp = await fetch(KB.dataUrl, { cache: "no-cache" });
        SITE = await resp.json();
        buildFilters();
        $("pf-go").addEventListener("click", function () { state.q = $("pf-query").value.trim(); run(); });
        $("pf-query").addEventListener("keydown", function (e) {
            if (e.key === "Enter") { state.q = $("pf-query").value.trim(); run(); }
        });
        $("pf-extra").addEventListener("keydown", function (e) {
            if (e.key === "Enter") { state.q = $("pf-query").value.trim(); run(); }
        });
        $("pf-sort").addEventListener("change", run);
        $("pf-y1").addEventListener("change", run);
        $("pf-y2").addEventListener("change", run);
        document.querySelectorAll('#fo-journal input, #fo-topic input, input[name="pf-oa"]').forEach(function (x) {
            x.addEventListener("change", run);
        });
        $("pf-clear").addEventListener("click", clearAll);
        $("pf-more").addEventListener("click", function () {
            renderSlice(state.loaded, true);
        });
        // 结果区事件委托：摘要展开、主题标签点击
        $("pf-results").addEventListener("click", function (e) {
            var t = e.target;
            if (t.classList.contains("pf-expand")) {
                var box = document.getElementById(t.dataset.target);
                var open = box.hidden;
                box.hidden = !open;
                t.textContent = open ? "收起摘要" : "展开摘要";
            } else if (t.classList.contains("chip")) {
                var cb = document.querySelector('#fo-topic input[value="' + t.dataset.topic.replace(/"/g, '\\"') + '"]');
                if (cb) { cb.checked = true; run(); }
            }
        });
        $("pf-note").textContent = SITE.cited_note || "";
        // URL 参数支持（主题页跳转过来时预置检索词）
        var params = new URLSearchParams(location.search);
        if (params.get("q")) { $("pf-query").value = params.get("q"); state.q = params.get("q"); run(); }
    }

    document.addEventListener("DOMContentLoaded", init);
})();
