#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
语义向量构建：用 Xenova/all-MiniLM-L6-v2（量化 ONNX）为全部论文生成 384 维向量。
与前端 transformers.js 使用同一模型与词表，保证文档向量与查询向量同空间。
输出: vectors.json {"n":..., "dim":384, "data":"<base64 float32>"}
      顺序与 papers-index.json 一致（同一 papers.jsonl 构建）。
用法:
  python build_vectors.py --limit 3    # 试跑
  python build_vectors.py --all        # 全量
"""
import argparse
import base64
import io
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".deps"))
import onnxruntime as ort  # noqa

MODELS = ROOT / "models" / "Xenova" / "all-MiniLM-L6-v2" / "resolve" / "main"
FILES = {
    "model_quantized.onnx": "onnx/model_quantized.onnx",
    "tokenizer.json": "tokenizer.json",
    "config.json": "config.json",
    "tokenizer_config.json": "tokenizer_config.json",
}
MIRRORS = [
    "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main/%s",
    "https://hf-mirror.com/Xenova/all-MiniLM-L6-v2/resolve/main/%s",
]
MAX_LEN = 128


def download(urls, dest, tries=8, wait=75):
    import time
    for attempt in range(tries):
        for u in urls:
            try:
                req = urllib.request.Request(u, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
                })
                data = urllib.request.urlopen(req, timeout=600).read()
                dest.write_bytes(data)
                return
            except Exception as e:  # noqa
                last = e
                print("  尝试失败 %s: %s" % (u, e))
        if attempt < tries - 1:
            print("  等待 %ds 后重试（%d/%d）..." % (wait, attempt + 2, tries))
            time.sleep(wait)
    raise RuntimeError("下载失败: %s" % last)


def load_model():
    for name, sub in FILES.items():
        p = MODELS / sub
        if not p.exists():
            print("下载 %s ..." % name)
            MODELS.mkdir(parents=True, exist_ok=True)
            (MODELS / sub).parent.mkdir(parents=True, exist_ok=True)
            download([m % sub for m in MIRRORS], p)
    sess = ort.InferenceSession(str(MODELS / "onnx" / "model_quantized.onnx"),
                                providers=["CPUExecutionProvider"])
    tok = json.loads((MODELS / "tokenizer.json").read_text(encoding="utf-8"))
    return sess, tok


class WordPiece:
    """MiniLM/BERT 词表的分词器（与 transformers.js 的 tokenizer.json 同源）。"""

    def __init__(self, tok_json):
        model = tok_json["model"]
        self.vocab = model["vocab"]
        self.unk_id = self.vocab.get(model.get("unk_token") or "[UNK]", 100)

    def basic(self, text):
        text = text.lower()
        out = []
        for ch in text:
            cat = unicodedata.category(ch)
            if ch in " \t\n\r\f":
                out.append(" ")
            elif cat == "Cc":
                continue
            elif cat.startswith("P"):
                out.append(" " + ch + " ")
            else:
                out.append(ch)
        return "".join(out).split()

    def wordpiece(self, word):
        if word in self.vocab:
            return [self.vocab[word]]
        ids, start = [], 0
        while start < len(word):
            end = len(word)
            found = None
            while start < end:
                sub = word[start:end]
                if start > 0:
                    sub = "##" + sub
                if sub in self.vocab:
                    found = self.vocab[sub]
                    break
                end -= 1
            if found is None:
                return [self.unk_id]
            ids.append(found)
            start = end
        return ids

    def encode(self, text):
        ids = [self.vocab.get("[CLS]", 101)]
        for w in self.basic(text)[: MAX_LEN - 2]:
            ids.extend(self.wordpiece(w))
            if len(ids) >= MAX_LEN - 1:
                break
        ids.append(self.vocab.get("[SEP]", 102))
        return ids


def embed(sess, tok, texts):
    """批量文本 → 平均池化 + L2 归一化的 384 维向量。"""
    n = len(texts)
    ids = np.zeros((n, MAX_LEN), dtype=np.int64)
    mask = np.zeros((n, MAX_LEN), dtype=np.int64)
    tids = np.zeros((n, MAX_LEN), dtype=np.int64)
    for i, t in enumerate(texts):
        enc = tok.encode(t)[:MAX_LEN]
        ids[i, :len(enc)] = enc
        mask[i, :len(enc)] = 1
    outputs = sess.run(None, {
        "input_ids": ids, "attention_mask": mask, "token_type_ids": tids,
    })
    hidden = outputs[0]                      # (n, seq, 384)
    mask3 = mask[:, :, None].astype("float32")
    pooled = (hidden * mask3).sum(axis=1) / mask3.sum(axis=1).clip(min=1)
    pooled /= np.linalg.norm(pooled, axis=1, keepdims=True).clip(min=1e-9)
    return pooled.astype("float32")


def paper_text(rec):
    parts = [rec.get("title") or ""]
    if rec.get("abstract"):
        parts.append(rec["abstract"])
    concepts = [c.get("name", "") for c in rec.get("concepts", []) if c.get("name")]
    parts.append(" ".join(concepts))
    if rec.get("keywords"):
        parts.append(" ".join(rec["keywords"]))
    return " ".join(parts)


def main():
    parser = argparse.ArgumentParser(description="语义向量构建")
    parser.add_argument("--limit", type=int, help="最多处理 N 篇")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--batch", type=int, default=32)
    args = parser.parse_args()

    rows = [json.loads(l) for l in
            (ROOT / "data" / "papers.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    if args.limit:
        rows = rows[:args.limit]
    print("论文数: %d" % len(rows))

    sess, tok = load_model()
    wp = WordPiece(tok)
    vecs = []
    for i in range(0, len(rows), args.batch):
        batch = rows[i:i + args.batch]
        embs = embed(sess, wp, [paper_text(r) for r in batch])
        vecs.append(embs)
        if (i // args.batch + 1) % 10 == 0:
            print("  进度 %d/%d" % (min(i + args.batch, len(rows)), len(rows)))
    arr = np.vstack(vecs)
    out = {"n": len(rows), "dim": int(arr.shape[1]), "model": "Xenova/all-MiniLM-L6-v2 (quantized)",
           "order": "与 papers-index.json 同序（同一 papers.jsonl 构建）",
           "data": base64.b64encode(arr.tobytes()).decode("ascii")}
    (ROOT / "vectors.json").write_text(json.dumps(out), encoding="utf-8")
    print("已输出 vectors.json：%d × %d" % (out["n"], out["dim"]))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
