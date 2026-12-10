/* FT50 OB 知识库 · 检索界面（Pagefind JS API + 本地向量语义检索）
   模式：关键词 / 语义（浏览器 MiniLM 向量）/ 混合（关键词+语义合并）
   筛选：期刊 / 年份区间 / OA / 研究主题；作者/关键词为附加检索词
   排序：相关性 / 日期 / 被引；分页加载；高亮；摘要展开收起 */
(function () {
    "use strict";
    var KB = window.KB || { base: "", pagefindJs: "/pagefind/pagefind.js", dataUrl: "/site-data.json" };
    var BASE = KB.base.replace(/\/$/, "");
    var pagefind, SITE, PAPERS = null, VECS = null, VECS_DIM = 384, extractor = null;

    var PAGE_SIZE = 10;
    var state = {
        mode: "kw", q: "", extra: "", journals: [], topic: [], oa: "",
        y1: "", y2: "", sort: "", loaded: 0, all: []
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

    /* ---------- 筛选面板 ---------- */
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
        var y = $("fo-year");
        y.innerHTML = '<div class="fopt"><label>从 <select id="pf-y1"><option value="">不限</option></select></label></div>' +
            '<div class="fopt"><label>到 <select id="pf-y2"><option value="">不限</option></select></label></div>';
        SITE.years.forEach(function (yr) {
            $("pf-y1").innerHTML += '<option value="' + yr + '">' + yr + "</option>";
            $("pf-y2").innerHTML += '<option value="' + yr + '">' + yr + "</option>";
        });
        var o = $("fo-oa");
        o.innerHTML = '<label class="fopt"><input type="radio" name="pf-oa" value=""> 全部</label>' +
            '<label class="fopt"><input type="radio" name="pf-oa" value="oa"> 仅 OA（开放获取）</label>' +
            '<label class="fopt"><input type="radio" name="pf-oa" value="closed"> 非 OA</label>';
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
            SITE.years.forEach(function (yr) { if (yr >= lo && yr <= hi) ys.push(yr); });
            filters.year = ys;
        }
        var sort = {};
        if (state.sort) {
            var p = state.sort.split(":");
            sort[p[0]] = p[1];
        }
        return { term: term, filters: filters, sort: sort };
    }

    function passesFilters(rec, filters) {
        if (filters.journal && filters.journal.indexOf(rec.j) === -1) return false;
        if (filters.oa && filters.oa.length === 1) {
            var wantOa = filters.oa[0] === "oa";
            var isOa = rec.oa && rec.oa !== "closed";
            if (wantOa !== isOa) return false;
        }
        if (filters.topic && filters.topic.length) {
            var hit = false;
            for (var i = 0; i < filters.topic.length; i++) {
                if (rec.top.indexOf(filters.topic[i]) !== -1) { hit = true; break; }
            }
            if (!hit) return false;
        }
        if (state.y1 && rec.y < state.y1) return false;
        if (state.y2 && rec.y > state.y2) return false;
        return true;
    }

    function sortRecords(items, sort) {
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
        }
    }

    /* ---------- 数据加载 ---------- */
    async function loadPapers() {
        if (!PAPERS) {
            var resp = await fetch(BASE + "/papers-index.json", { cache: "no-cache" });
            PAPERS = await resp.json();
        }
        return PAPERS;
    }

    async function loadVectors() {
        if (!VECS) {
            var j = await (await fetch(BASE + "/vectors.json", { cache: "no-cache" })).json();
            VECS_DIM = j.dim;
            var bin = atob(j.data);
            var bytes = new Uint8Array(bin.length);
            for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
            VECS = new Float32Array(bytes.buffer);
        }
        return VECS;
    }

    async function loadModel() {
        if (extractor) return extractor;
        var status = $("pf-status");
        status.textContent = "正在加载语义模型（约 23MB，首次较慢，浏览器缓存后很快）…";
        var tf = await import("https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.4.1/dist/transformers.web.min.js");
        tf.env.remoteHost = BASE + "/models/";
        tf.env.allowLocalModels = false;
        extractor = await tf.pipeline("feature-extraction", "Xenova/all-MiniLM-L6-v2",
            { pooling: "mean", normalize: true });
        return extractor;
    }

    /* ---------- 检索 ---------- */
    function cosineSearch(queryVec, topK) {
        var out = [];
        var n = Math.floor(VECS.length / VECS_DIM);
        for (var i = 0; i < n; i++) {
            var s = 0, base = i * VECS_DIM;
            for (var d = 0; d < VECS_DIM; d++) s += queryVec[d] * VECS[base + d];
            out.push({ i: i, s: s });
        }
        out.sort(function (a, b) { return b.s - a.s; });
        return out.slice(0, topK || 40);
    }

    function semanticResults(queryVec, filters) {
        var hits = cosineSearch(queryVec, 80);
        var out = [];
        for (var k = 0; k < hits.length; k++) {
            var rec = PAPERS[hits[k].i];
            if (!rec) continue;
            if (!passesFilters(rec, filters)) continue;
            var obj = Object.assign({}, rec, { score: hits[k].s, match: "sem" });
            out.push(obj);
            if (out.length >= 50) break;
        }
        return out;
    }

    async function runSemantic(filters) {
        var status = $("pf-status");
        try {
            await loadModel();
            await loadPapers();
            await loadVectors();
            var out = await extractor(state.q, { pooling: "mean", normalize: true });
            var qv = out.data;
            var items = semanticResults(qv, filters);
            if (state.sort) sortRecords(items, { date: state.sort.date, cited_by: state.sort.cited_by });
            state.all = items;
            status.innerHTML = "共 <strong>" + items.length + "</strong> 条语义相关结果" +
                ' <span class="pf-sortnote">（分数为语义相似度，非论文质量评分）</span>';
            await renderSlice(0, false);
        } catch (e) {
            status.textContent = "语义搜索失败：" + e + "（若网络无法加载模型，请改用关键词搜索）";
        }
    }

    async function runMixed(filters, sort) {
        var status = $("pf-status");
        status.textContent = "混合检索中…";
        try {
            await loadPapers();
            await loadVectors();
            // 关键词侧（pagefind）
            var kwMap = {};   // url -> {rec, rank}
            var search = await pagefind.search(state.q, { filters: filters, sort: sort });
            var items = search.results || [];
            for (var i = 0; i < items.length && i < 60; i++) {
                var d = await items[i].data();
                kwMap[d.url] = { d: d, rank: i };
            }
            // 语义侧
            await loadModel();
            var out = await extractor(state.q, { pooling: "mean", normalize: true });
            var sem = semanticResults(out.data, filters);
            var byUrl = {};
            sem.forEach(function (r) { byUrl[norm(r.u)] = r; });
            // 合并
            var merged = [];
            Object.keys(kwMap).forEach(function (u) {
                var k = kwMap[u];
                var s = byUrl[norm(u)];
                var score = 0.5 * (1 - k.rank / Math.max(items.length, 1));
                var match = "kw";
                if (s) { score = 0.5 * score + 0.5 * (0.5 + s.score / 2); match = "both"; }
                merged.push({ url: norm(u), kw: k, sem: s, score: score, match: match });
            });
            sem.forEach(function (r) {
                if (!kwMap[norm(r.u)]) merged.push({ url: norm(r.u), kw: null, sem: r, score: 0.5 + r.score / 2, match: "sem" });
            });
            merged.sort(function (a, b) { return b.score - a.score; });
            state.all = merged;
            status.innerHTML = "共 <strong>" + merged.length + "</strong> 条混合结果" +
                ' <span class="pf-sortnote">（双命中 = 关键词与语义都匹配；分数为检索相关度，非质量评分）</span>';
            await renderSlice(0, false);
        } catch (e) {
            status.textContent = "混合搜索失败：" + e;
        }
    }

    /* ---------- 渲染 ---------- */
    function matchBadge(m) {
        if (m === "both") return '<span class="badge badge-both">双命中</span>';
        if (m === "sem") return '<span class="badge badge-sem">语义命中</span>';
        return '<span class="badge badge-kw">关键词命中</span>';
    }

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
        var score = (o.score !== undefined && o.score !== null)
            ? '<span class="badge badge-score">相关度 ' + o.score.toFixed(3) + "</span>" : "";
        var match = o.match ? matchBadge(o.match) : "";
        var expandId = "pf-exp-" + Math.random().toString(36).slice(2);
        el.innerHTML =
            '<h3 class="pf-title"><a href="' + esc(norm(o.u || o.url)) + '">' + esc(o.t || o.title) + "</a></h3>" +
            '<div class="pf-meta">' + esc(o.a || o.authors || "") +
            ' <span class="pf-journal">' + esc(o.j || o.journal || "") + " · " + esc(o.y || o.year || "") + "</span></div>" +
            '<div class="pf-badges">' + oaBadge + " " + cited + " " + score + " " + match + " " + doi + "</div>" +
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
            if (it.kw && it.kw.d) { // 混合结果
                var d = it.kw.d;
                $("pf-results").appendChild(cardFromObj({
                    u: d.url, t: d.meta && d.meta.title, a: d.meta && d.meta.authors,
                    j: d.meta && d.meta.journal, y: d.meta && d.meta.year,
                    oa: d.meta && d.meta.oa, doi: d.meta && d.meta.doi,
                    c: d.meta && d.meta.cited, top: ((d.meta && d.meta.topics) || "").split(" · ").filter(Boolean),
                    score: it.score, match: it.match, abs: it.sem ? it.sem.abs : ""
                }, d.excerpt || ""));
            } else if (it.sem) { // 混合中仅语义命中
                $("pf-results").appendChild(cardFromObj(
                    Object.assign({}, it.sem, { score: it.score, match: it.match }), ""));
            } else if (it.data) { // pagefind 关键词结果
                var d2 = await it.data();
                $("pf-results").appendChild(cardFromObj({
                    u: d2.url, t: d2.meta && d2.meta.title, a: d2.meta && d2.meta.authors,
                    j: d2.meta && d2.meta.journal, y: d2.meta && d2.meta.year,
                    oa: d2.meta && d2.meta.oa, doi: d2.meta && d2.meta.doi,
                    c: d2.meta && d2.meta.cited, top: ((d2.meta && d2.meta.topics) || "").split(" · ").filter(Boolean)
                }, d2.excerpt || ""));
            } else { // 浏览/语义记录
                $("pf-results").appendChild(cardFromObj(it,
                    esc((it.abs || "").slice(0, 180)) + (it.abs && it.abs.length > 180 ? "…" : "")));
            }
        }
        state.loaded = start + items.length;
        $("pf-more").hidden = state.loaded >= state.all.length;
    }

    /* ---------- 主流程 ---------- */
    async function run() {
        readState();
        var spec = buildQueryAndFilters();
        var status = $("pf-status");
        if (!state.q.trim() && !spec.term) {
            if (!Object.keys(spec.filters).length) {
                status.textContent = state.mode === "kw"
                    ? "输入关键词开始搜索，或展开上方筛选条件浏览。"
                    : "请输入研究问题（自然语言）后搜索，或展开筛选条件浏览。";
                $("pf-results").innerHTML = "";
                $("pf-more").hidden = true;
                return;
            }
            // 无关键词、有筛选：浏览模式
            status.textContent = "筛选浏览中…";
            try {
                var recs = (await loadPapers()).filter(function (p) { return passesFilters(p, spec.filters); });
                sortRecords(recs, spec.sort);
                if (!spec.sort) sortRecords(recs, { date: "desc" });
                state.all = recs;
                status.innerHTML = "共 <strong>" + recs.length + "</strong> 条结果（浏览模式：默认按最新排序）";
                await renderSlice(0, false);
            } catch (e) {
                status.textContent = "浏览失败：" + e;
            }
            return;
        }
        if (state.mode === "sem") {
            await runSemantic(spec.filters);
            return;
        }
        if (state.mode === "mix") {
            await runMixed(spec.filters, spec.sort);
            return;
        }
        // 关键词模式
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

        var placeholders = {
            kw: "输入关键词，回车搜索（如 employee voice）",
            sem: "用自然语言描述研究问题（如：生成式AI如何影响员工创造力？）",
            mix: "输入关键词或研究问题，回车搜索"
        };
        document.querySelectorAll("#pf-mode .mode-btn").forEach(function (btn) {
            btn.addEventListener("click", function () {
                document.querySelectorAll("#pf-mode .mode-btn").forEach(function (b) { b.classList.remove("active"); });
                btn.classList.add("active");
                state.mode = btn.dataset.mode;
                $("pf-query").placeholder = placeholders[state.mode];
                if (state.q) run();
            });
        });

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
        $("pf-more").addEventListener("click", function () { renderSlice(state.loaded, true); });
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
        var params = new URLSearchParams(location.search);
        if (params.get("q")) { $("pf-query").value = params.get("q"); state.q = params.get("q"); run(); }
    }

    document.addEventListener("DOMContentLoaded", init);
})();
