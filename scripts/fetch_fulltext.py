#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OA 全文富化：下载 OA 论文 PDF → 提取纯文本 → fulltext/<期刊>/<年份>/<doi>.txt
仅处理带 CC 许可的 OA 论文（公开仓库合规）；订阅论文一律跳过。
用法:
  python fetch_fulltext.py --limit 3        # 试跑
  python fetch_fulltext.py --all            # 全部 OA 论文
  python fetch_fulltext.py --all --force    # 重做已有
依赖: PyMuPDF（已装于 .deps/，pip install --target .deps pymupdf）
"""
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".deps"))
sys.path.insert(0, str(ROOT / "scripts"))

from build_kb import slugify, doi_slug  # noqa

DATA_DIR = ROOT / "data"
FULLTEXT_DIR = ROOT / "fulltext"
TMP_DIR = FULLTEXT_DIR / ".tmp"
MANIFEST_PATH = DATA_DIR / "fulltext_manifest.json"


def load_config():
    return json.loads((ROOT / "config" / "journals.json").read_text(encoding="utf-8"))


def http_get_bytes(url, headers, timeout=120):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def http_get_json(url, params, headers, timeout=60):
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def unpaywall_pdf(doi, email):
    """Unpaywall 查询 OA PDF 直链（免费，需 email 参数）。"""
    try:
        data = http_get_json(
            "https://api.unpaywall.org/v2/%s" % doi,
            {"email": email},
            {"User-Agent": "ft50-ob-kb/1.0 (mailto:%s)" % email},
        )
        loc = data.get("best_oa_location") or {}
        return loc.get("url_for_pdf") or loc.get("url") or "", loc.get("license") or ""
    except Exception:
        return "", ""


def openalex_pdf_urls(oid, email):
    try:
        data = http_get_json(
            "https://api.openalex.org/works/%s" % oid.split("/")[-1],
            {"mailto": email},
            {"User-Agent": "ft50-ob-kb/1.0 (mailto:%s)" % email},
        )
        return [loc.get("pdf_url") for loc in (data.get("locations") or []) if loc.get("pdf_url")]
    except Exception:
        return []


def extract_text(pdf_bytes, slug):
    try:
        import pymupdf as fitz  # PyMuPDF >= 1.24
    except ImportError:
        import fitz  # 旧版
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path = TMP_DIR / ("%s.pdf" % slug)
    pdf_path.write_bytes(pdf_bytes)
    try:
        doc = fitz.open(str(pdf_path))
        text = "\n\n".join(page.get_text() for page in doc)
        doc.close()
    finally:
        if pdf_path.exists():
            pdf_path.unlink()
    return text


def main():
    parser = argparse.ArgumentParser(description="OA 全文富化")
    parser.add_argument("--limit", type=int, help="最多处理 N 篇（试跑用）")
    parser.add_argument("--all", action="store_true", help="处理全部 OA 论文")
    parser.add_argument("--force", action="store_true", help="已处理过的也重做")
    args = parser.parse_args()

    cfg = load_config()
    email = cfg.get("contact_email", "researcher@example.com")
    rows = [json.loads(l) for l in (DATA_DIR / "papers.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    manifest = {}
    if MANIFEST_PATH.exists():
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    UA = {"User-Agent": "ft50-ob-kb/1.0 (mailto:%s)" % email}
    stats = {
        "success": 0, "no_cc_license": 0, "no_pdf": 0,
        "download_failed": 0, "extract_failed": 0, "too_short": 0, "skipped_existing": 0,
    }
    n_done = 0

    for rec in rows:
        if not rec.get("oa_is_oa"):
            continue
        if args.limit and n_done >= args.limit:
            break
        doi = rec["doi"]
        if doi in manifest and not args.force:
            stats["skipped_existing"] += 1
            n_done += 1
            continue
        n_done += 1

        # 先问 Unpaywall：拿 pdf 直链 + 权威许可（OpenAlex 的 license 字段经常缺失）
        pdf_url, upw_license = unpaywall_pdf(doi, email)
        time.sleep(0.3)
        license_str = (upw_license or rec.get("oa_license") or "").lower()
        if "cc" not in license_str:
            stats["no_cc_license"] += 1
            print("[%s] %s 无 CC 许可（unpaywall=%r，openalex=%r），跳过" %
                  (rec["journal"], doi, upw_license, rec.get("oa_license")))
            continue
        if not pdf_url:
            for u in rec.get("oa_pdf_urls", []):
                if u:
                    pdf_url = u
                    break
        if not pdf_url and rec.get("openalex_id"):
            for u in openalex_pdf_urls(rec["openalex_id"], email):
                if u:
                    pdf_url = u
                    break
            time.sleep(0.3)
        if not pdf_url:
            print("[%s] %s 无 PDF 直链，跳过" % (rec["journal"], doi))
            stats["no_pdf"] += 1
            continue

        print("[%s] 下载 %s" % (rec["journal"], doi))
        try:
            data = http_get_bytes(pdf_url, UA, timeout=120)
        except Exception as e:
            print("  下载失败: %s" % e)
            stats["download_failed"] += 1
            time.sleep(0.5)
            continue
        if not (data[:5] == b"%PDF-"):
            print("  非 PDF 内容，跳过")
            stats["download_failed"] += 1
            time.sleep(0.5)
            continue

        try:
            text = extract_text(data, doi_slug(doi))
        except Exception as e:
            print("  提取失败: %s" % e)
            stats["extract_failed"] += 1
            continue
        if len(text) < 2000:
            print("  文本过短（%d 字符），跳过" % len(text))
            stats["too_short"] += 1
            continue

        jslug = slugify(rec["journal"])
        year = str(rec["year"] or "unknown")
        out_dir = FULLTEXT_DIR / jslug / year
        out_dir.mkdir(parents=True, exist_ok=True)
        rel = out_dir / ("%s.txt" % doi_slug(doi))
        header = "%s\n%s\nDOI: %s\nOA: %s | License: %s\n\n" % (
            rec["title"], rec["doi_url"], doi, rec.get("oa_status") or "", license_str)
        rel.write_text(header + text, encoding="utf-8")
        manifest[doi] = {
            "path": str(rel.relative_to(ROOT)),
            "license": license_str,
            "source": pdf_url,
            "chars": len(text),
            "date": time.strftime("%Y-%m-%d"),
        }
        stats["success"] += 1
        print("  OK %d 字符" % len(text))
        time.sleep(0.5)

    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("=" * 60)
    print("完成: %s" % json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
