#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
研究主题聚类（功能三）：复用语义向量做 PCA + k-means，生成 topics.json。
- 每个主题：名称（TF-IDF 关键词组合）、论文数、关键词、代表论文、年份趋势、质心
- 软归属：每篇记录与各簇质心的 top-3 相似度（超阈值多标签）
- 主题名可人工调整：直接编辑 topics.json 的 name 字段后重新部署
输出: topics.json
用法: python build_topics.py --k 16 [--seed 42]
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def load_vectors():
    j = json.loads((ROOT / "vectors.json").read_text(encoding="utf-8"))
    import base64
    arr = np.frombuffer(base64.b64decode(j["data"]), dtype="float32").reshape(j["n"], j["dim"])
    return arr


def pca(X, k=2):
    Xc = X - X.mean(axis=0, keepdims=True)
    u, s, vt = np.linalg.svd(Xc, full_matrices=False)
    return (u[:, :k] * s[:k]).astype("float32")


def kmeans(X, k, seed=42, iters=30):
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(X), size=k, replace=False)
    C = X[idx].copy()
    labels = np.zeros(len(X), dtype=np.int64)
    for _ in range(iters):
        # 余弦相似度分配（向量已 L2 归一化 → 点积）
        sims = X @ C.T
        labels = sims.argmax(axis=1)
        newC = np.zeros_like(C)
        for j in range(k):
            m = labels == j
            if m.any():
                c = X[m].mean(axis=0)
                newC[j] = c / (np.linalg.norm(c) + 1e-9)
            else:
                newC[j] = C[j]
        if np.allclose(newC, C):
            C = newC
            break
        C = newC
    return labels, C


def tfidf_keywords(rows, labels, k, top=6):
    """每个簇的 TF-IDF 关键词（在标题+摘要上统计）。"""
    import re
    stop = set("""the a an and or of to in for on with by as is are was were be been being
        that this these those it its from at which who whom whose we you they he she
        their them our your his her into over under between through during using used
        use based within among across also may can could should would will not no
        more most less such than then when where why how what all both each few
        study research paper results findings data we our based examined findings
        effects effect relationship relationships model models approach""".split())
    docs = []
    for r in rows:
        text = (r.get("title") or "") + " " + (r.get("abstract") or "")
        words = re.findall(r"[a-z]+", text.lower())
        docs.append([w for w in words if w not in stop and len(w) > 2])
    # DF
    df = Counter()
    for d in docs:
        df.update(set(d))
    n = len(docs)
    out = []
    for j in range(k):
        idx = np.where(labels == j)[0]
        tf = Counter()
        for i in idx:
            tf.update(docs[i])
        scored = []
        for w, c in tf.items():
            idf = np.log((n + 1) / (df[w] + 1)) + 1
            scored.append((c * idf, w))
        scored.sort(reverse=True)
        out.append([w for _, w in scored[:top]])
    return out


def name_topic(keywords):
    return " · ".join(keywords[:3])


def main():
    parser = argparse.ArgumentParser(description="研究主题聚类")
    parser.add_argument("--k", type=int, default=16)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--min-sim", type=float, default=0.30,
                        help="软归属阈值：与质心相似度超过该值即归入该主题")
    args = parser.parse_args()

    rows = [json.loads(l) for l in
            (ROOT / "data" / "papers.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    X = load_vectors()
    assert len(rows) == len(X), "papers.jsonl 与 vectors.json 数量不一致，先重建向量"
    print("聚类 %d 篇论文 → k=%d ..." % (len(rows), args.k))

    labels, C = kmeans(X, args.k, seed=args.seed)
    kws = tfidf_keywords(rows, labels, args.k)

    # 软归属：top-3 质心相似度（含主簇）
    sims = X @ C.T
    top3 = np.argsort(-sims, axis=1)[:, :3]

    # 组装 topics.json
    journals = Counter(r["journal"] for r in rows)
    topics = []
    for j in range(args.k):
        idx = np.where(labels == j)[0]
        if len(idx) == 0:
            continue
        # 代表论文：离质心最近的 3 篇
        dist = sims[idx, j]
        rep_idx = idx[np.argsort(-dist)[:3]]
        reps = []
        for i in rep_idx:
            r = rows[i]
            from build_kb import slugify, doi_slug  # noqa
            jslug = slugify(r["journal"])
            year = str(r["year"] or "unknown")
            reps.append({
                "title": r["title"],
                "journal": r["journal"],
                "year": r["year"],
                "doi": r["doi"],
                "url": "/papers/%s/%s/%s.html" % (jslug, year, doi_slug(r["doi"])),
            })
        trend = Counter()
        for i in idx:
            trend[str(rows[i].get("year") or "unknown")] += 1
        topics.append({
            "id": j,
            "name": name_topic(kws[j]),
            "auto_name": True,
            "keywords": kws[j],
            "count": int(len(idx)),
            "representative": reps,
            "trend": dict(sorted(trend.items())),
            "centroid": [round(float(x), 4) for x in C[j][:8]],  # 前 8 维用于关联度计算
        })

    # 主题间关联：质心余弦相似度（向量已归一化 → 点积）
    for a in topics:
        rel = []
        for b in topics:
            if a["id"] == b["id"]:
                continue
            ca, cb = np.array(a["centroid"]), np.array(b["centroid"])
            s = float(np.dot(ca, cb) / (np.linalg.norm(ca) * np.linalg.norm(cb) + 1e-9))
            if s > 0.35:
                rel.append({"id": b["id"], "name": b["name"], "sim": round(s, 3)})
        rel.sort(key=lambda x: -x["sim"])
        a["related"] = rel[:5]

    # 二维布局：对质心做 PCA（topics.json 存储 xy，前端直接渲染）
    cmat = np.array([t["centroid"] for t in topics])
    xy = pca(cmat, k=2)
    xys = xy - xy.mean(axis=0)
    scale = max(np.abs(xys).max(axis=0)) + 1e-9
    for i, t in enumerate(topics):
        t["xy"] = [round(float(xys[i, 0] / scale * 100), 1),
                   round(float(xys[i, 1] / scale * 100), 1)]

    # 论文 → 主题映射（软归属）
    paper_topics = []
    for i in range(len(rows)):
        hits = []
        for k in range(3):
            j = int(top3[i, k])
            s = float(sims[i, j])
            if s >= args.min_sim or k == 0:
                hits.append({"id": j, "sim": round(s, 3)})
        paper_topics.append(hits[:3])

    out = {
        "k": args.k,
        "model": "Xenova/all-MiniLM-L6-v2",
        "method": "向量 + PCA(展示) + k-means(余弦)",
        "note": "自动聚类结果，非权威学术分类；主题名可在 topics.json 中人工修改",
        "n_papers": len(rows),
        "min_sim": args.min_sim,
        "topics": topics,
        "paper_topics": paper_topics,
    }
    (ROOT / "topics.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print("已输出 topics.json：%d 个主题" % len(topics))
    for t in topics:
        print("  [%2d] %-55s %4d 篇" % (t["id"], t["name"], t["count"]))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
