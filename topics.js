/* 研究主题地图：渲染 topics.json（聚类图 + 主题卡片 + 主题论文列表） */
(function () {
    "use strict";
    var KB = window.KB || { base: "" };
    var BASE = KB.base.replace(/\/$/, "");
    var TOPICS, PAPERS, PAPER_TOPICS, SITE;
    var current = null;

    function esc(s) {
        return String(s == null ? "" : s)
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }

    function norm(u) {
        if (!u) return u;
        if (/^(https?:)?\/\//.test(u)) return u;
        if (u.charAt(0) === "/") {
            if (BASE && u.indexOf(BASE + "/") !== 0) return BASE + u;
            return u;
        }
        return u;
    }

    function shortName(t) {
        var k = t.name.split(" · ");
        return k.slice(0, 2).join(" · ");
    }

    /* ---------- 二维分布图 ---------- */
    function renderMap() {
        var svg = document.getElementById("topic-map");
        svg.innerHTML = "";
        var maxCount = Math.max.apply(null, TOPICS.topics.map(function (t) { return t.count; }));
        TOPICS.topics.forEach(function (t) {
            var r = 7 + 20 * (t.count / maxCount);
            var g = document.createElementNS("http://www.w3.org/2000/svg", "g");
            g.setAttribute("transform", "translate(" + t.xy[0] + "," + t.xy[1] + ")");
            g.style.cursor = "pointer";
            var c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
            c.setAttribute("r", r);
            c.setAttribute("fill", "#0969da");
            c.setAttribute("fill-opacity", "0.28");
            c.setAttribute("stroke", "#0969da");
            var txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
            txt.setAttribute("y", r + 12);
            txt.setAttribute("text-anchor", "middle");
            txt.setAttribute("font-size", "9");
            txt.setAttribute("fill", "#1f2328");
            txt.textContent = shortName(t);
            g.appendChild(c);
            g.appendChild(txt);
            g.addEventListener("click", function () { openPanel(t.id); });
            g.addEventListener("mouseenter", function () { c.setAttribute("fill-opacity", "0.5"); });
            g.addEventListener("mouseleave", function () { c.setAttribute("fill-opacity", "0.28"); });
            svg.appendChild(g);
        });
    }

    /* ---------- 主题卡片 ---------- */
    function sparkline(trend) {
        var years = Object.keys(trend).sort();
        if (!years.length) return "";
        var vals = years.map(function (y) { return trend[y]; });
        var max = Math.max.apply(null, vals);
        var W = 130, H = 34, pad = 3;
        var pts = years.map(function (y, i) {
            var x = pad + i * (W - 2 * pad) / Math.max(years.length - 1, 1);
            var yv = H - pad - (vals[i] / max) * (H - 2 * pad);
            return x.toFixed(1) + "," + yv.toFixed(1);
        });
        return '<svg class="spark" viewBox="0 0 ' + W + " " + H + '" aria-hidden="true">' +
            '<polyline points="' + pts.join(" ") + '" fill="none" stroke="#0969da" stroke-width="1.5"/>' +
            '<text x="' + pad + '" y="' + (H - 1) + '" font-size="7" fill="#8b949e">' + years[0] + "</text>" +
            '<text x="' + (W - 26) + '" y="' + (H - 1) + '" font-size="7" fill="#8b949e">' + years[years.length - 1] + "</text>" +
            "</svg>";
    }

    function renderGrid() {
        var grid = document.getElementById("topic-grid");
        grid.innerHTML = "";
        TOPICS.topics.forEach(function (t) {
            var card = document.createElement("div");
            card.className = "topic-card";
            var reps = t.representative.map(function (r) {
                return '<li><a href="' + esc(norm(r.url)) + '">' + esc(r.title) + "</a>" +
                    ' <span class="tp-j">' + esc(r.journal) + " · " + esc(r.year) + "</span></li>";
            }).join("");
            var rel = (t.related || []).slice(0, 3).map(function (x) {
                return '<button class="chip" type="button" data-topic="' + x.id + '">' + esc(x.name.split(" · ")[0]) + "</button>";
            }).join("");
            card.innerHTML =
                '<h3 class="topic-name" data-topic="' + t.id + '">' + esc(t.name) + "</h3>" +
                '<div class="tp-count">' + t.count + " 篇论文</div>" +
                '<div class="tp-keywords">' + t.keywords.map(function (k) {
                    return '<span class="kw">' + esc(k) + "</span>";
                }).join("") + "</div>" +
                sparkline(t.trend) +
                '<div class="tp-reps"><div class="tp-sub">代表论文</div><ul>' + reps + "</ul></div>" +
                (rel ? '<div class="tp-sub">相关主题</div><div class="tp-rel">' + rel + "</div>" : "");
            card.addEventListener("click", function (e) {
                if (e.target.tagName === "A") return;
                var id = e.target.dataset && e.target.dataset.topic;
                openPanel(id !== undefined ? parseInt(id, 10) : t.id);
            });
            grid.appendChild(card);
        });
    }

    /* ---------- 主题论文面板 ---------- */
    function topicPapers(id) {
        var out = [];
        for (var i = 0; i < PAPER_TOPICS.length; i++) {
            var hits = PAPER_TOPICS[i] || [];
            for (var k = 0; k < hits.length; k++) {
                if (hits[k].id === id) {
                    out.push({ idx: i, sim: hits[k].sim, primary: k === 0 });
                    break;
                }
            }
        }
        out.sort(function (a, b) { return b.sim - a.sim; });
        return out;
    }

    function renderList() {
        var id = current;
        var t = TOPICS.topics[id];
        var items = topicPapers(id);
        var jf = document.getElementById("tp-journal").value;
        var yf = document.getElementById("tp-year").value;
        var of = document.getElementById("tp-oa").value;
        var list = document.getElementById("tp-list");
        list.innerHTML = "";
        var shown = 0;
        var cap = 200;
        items.forEach(function (it) {
            if (shown >= cap) return;
            var p = PAPERS[it.idx];
            if (!p) return;
            if (jf && p.j !== jf) return;
            if (yf && p.y !== yf) return;
            if (of === "oa" && (!p.oa || p.oa === "closed")) return;
            if (of === "closed" && p.oa && p.oa !== "closed") return;
            shown++;
            var div = document.createElement("div");
            div.className = "tp-item";
            var oaB = (!p.oa || p.oa === "closed")
                ? '<span class="badge badge-closed">非OA</span>'
                : '<span class="badge badge-oa">OA</span>';
            div.innerHTML =
                '<div class="tp-item-title"><a href="' + esc(norm(p.u)) + '">' + esc(p.t) + "</a>" +
                ' <span class="badge badge-score">相关度 ' + it.sim.toFixed(3) + "</span></div>" +
                '<div class="tp-item-meta">' + esc(p.a) + " · " + esc(p.j) + " · " + esc(p.y) +
                " · " + oaB + ' · <a class="pf-doi" href="https://doi.org/' + esc(p.doi) + '" target="_blank" rel="noopener">DOI</a></div>';
            list.appendChild(div);
        });
        if (shown >= cap) {
            var note = document.createElement("p");
            note.className = "map-note";
            note.textContent = "仅显示前 " + cap + " 篇，其余请在搜索页按主题标签继续检索。";
            list.appendChild(note);
        }
        if (shown === 0) {
            list.innerHTML = '<p class="map-note">当前筛选条件下无论文。</p>';
        }
    }

    function openPanel(id) {
        current = id;
        var t = TOPICS.topics[id];
        document.getElementById("tp-name").textContent = t.name;
        document.getElementById("tp-meta").innerHTML =
            t.count + " 篇论文 · 关键词：" + t.keywords.map(esc).join("、");
        document.getElementById("tp-search").href =
            BASE + "/index.html?q=" + encodeURIComponent(t.keywords.slice(0, 3).join(" "));
        var panel = document.getElementById("topic-panel");
        panel.hidden = false;
        renderList();
        panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    /* ---------- 初始化 ---------- */
    async function init() {
        TOPICS = await (await fetch(BASE + "/topics.json", { cache: "no-cache" })).json();
        PAPERS = await (await fetch(BASE + "/papers-index.json", { cache: "no-cache" })).json();
        PAPER_TOPICS = TOPICS.paper_topics;
        SITE = await (await fetch(BASE + "/site-data.json", { cache: "no-cache" })).json();
        // 面板筛选选项
        var jsel = document.getElementById("tp-journal");
        SITE.journals.forEach(function (x) {
            jsel.innerHTML += '<option value="' + esc(x.name) + '">' + esc(x.name) + "</option>";
        });
        var ysel = document.getElementById("tp-year");
        SITE.years.forEach(function (y) {
            ysel.innerHTML += '<option value="' + y + '">' + y + "</option>";
        });
        document.getElementById("tp-close").addEventListener("click", function () {
            document.getElementById("topic-panel").hidden = true;
        });
        document.getElementById("tp-journal").addEventListener("change", renderList);
        document.getElementById("tp-year").addEventListener("change", renderList);
        document.getElementById("tp-oa").addEventListener("change", renderList);
        renderMap();
        renderGrid();
    }

    document.addEventListener("DOMContentLoaded", init);
})();
