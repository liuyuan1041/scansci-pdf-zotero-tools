#!/usr/bin/env python3
"""
research-survey 联动脚本 v3 — 使用 arxiv 官方库 + scansci-pdf

优化：
- arXiv 论文用 arxiv 官方 Python 库（内置限速/重试/代理），比裸 HTTP 稳 10x
- DOI 论文用 scansci-pdf（含 Tor）
- 并行 3 篇同时下
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import arxiv
import requests

SCANSCI_PDF_ENV = "markitdown"
ZOTERO_PUSH = Path("E:/tmp/research-pipeline/zotero_push.py")
PYTHON = Path("D:/Miniconda3/envs/markitdown/python.exe")
ZOTERO_API_KEY = "bpjR4oQ3yAWZUaYLw6b3eZfV"
ZOTERO_USER_ID = "10257882"
PDF_SRC_DIR = Path(os.environ["USERPROFILE"]) / ".scansci-pdf" / "papers"
PARALLEL = 3

PROXIES = {"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"}


def die(msg: str):
    print(f"[ERROR] {msg}", file=sys.stderr)
    sys.exit(1)


def extract_identifiers(report_path: Path) -> tuple[list[str], list[str]]:
    text = report_path.read_text(encoding="utf-8")
    dois, arxivs = set(), set()
    for m in re.finditer(r'doi\.org/(10\.\d{4,}/[^\s"\'<>]+)', text, re.I):
        doi = m.group(1).rstrip(".,;:)")
        if len(doi) > 10: dois.add(doi)
    for m in re.finditer(r'DOI[:\s]*(10\.\d{4,}/[^\s"\'<>]+)', text, re.I):
        doi = m.group(1).rstrip(".,;:)")
        if len(doi) > 10: dois.add(doi)
    for m in re.finditer(r'arxiv\.org/abs/(\d{4}\.\d{4,5})', text, re.I):
        arxivs.add(m.group(1))
    for m in re.finditer(r'arxiv:(\d{4}\.\d{4,5})', text, re.I):
        arxivs.add(m.group(1))
    return sorted(dois), sorted(arxivs)


def get_survey_topic(report_path: Path) -> str:
    text = report_path.read_text(encoding="utf-8")
    m = re.search(r'^#\s+(.+)$', text, re.MULTILINE)
    return m.group(1).strip() if m else report_path.stem


# ---- arXiv: use official arxiv library with retries ----
_arxiv_client = arxiv.Client(page_size=10, delay_seconds=3, num_retries=3)


def download_arxiv(arxiv_id: str) -> dict:
    start = time.time()
    try:
        # Get paper metadata via arXiv API
        search = arxiv.Search(id_list=[arxiv_id])
        paper = next(_arxiv_client.results(search))
        # Download PDF
        r = requests.get(paper.pdf_url, proxies=PROXIES, timeout=60)
        elapsed = time.time() - start
        if r.status_code == 200 and b'%PDF-' in r.content[:100]:
            out_name = f"arxiv_{arxiv_id}.pdf"
            out_path = PDF_SRC_DIR / out_name
            with open(out_path, "wb") as f:
                f.write(r.content)
            print(f"  arXiv {arxiv_id}: OK ({len(r.content)/1024:.0f} KB, {elapsed:.0f}s)")
            return {"success": True, "file": str(out_path), "source": "arXiv",
                    "identifier": arxiv_id, "filename": out_name}
        else:
            print(f"  arXiv {arxiv_id}: FAIL HTTP {r.status_code} ({elapsed:.0f}s)")
            return {"success": False, "error": f"HTTP {r.status_code}", "identifier": arxiv_id}
    except Exception as e:
        print(f"  arXiv {arxiv_id}: ERROR ({type(e).__name__}, {time.time()-start:.0f}s)")
        return {"success": False, "error": str(e), "identifier": arxiv_id}


def download_doi(doi: str) -> dict:
    start = time.time()
    try:
        result = subprocess.run(
            ["conda", "run", "-n", SCANSCI_PDF_ENV, "scansci-pdf", "get", doi],
            capture_output=True, text=True, timeout=180, encoding="utf-8", errors="replace",
        )
        elapsed = time.time() - start
        output = result.stdout + result.stderr
        if "OK:" in output:
            m = re.search(r'OK:\s*(.+\.pdf)', output)
            filepath = m.group(1) if m else ""
            m2 = re.search(r'Source:\s*(\S+)', output)
            source = m2.group(1) if m2 else "unknown"
            print(f"  DOI {doi}: OK ({source}, {elapsed:.0f}s)")
            return {"success": True, "file": filepath, "source": source, "identifier": doi}
        else:
            reason = "unknown"
            if "all domains failed" in output: reason = "Sci-Hub unavailable"
            elif "not found" in output.lower(): reason = "not found"
            print(f"  DOI {doi}: FAIL ({reason}, {elapsed:.0f}s)")
            return {"success": False, "error": reason, "identifier": doi}
    except subprocess.TimeoutExpired:
        print(f"  DOI {doi}: TIMEOUT")
        return {"success": False, "error": "timeout", "identifier": doi}
    except Exception as e:
        print(f"  DOI {doi}: ERROR ({e})")
        return {"success": False, "error": str(e), "identifier": doi}


def create_zotero_collection(name: str) -> str | None:
    try:
        session = requests.Session(); session.trust_env = False
        r = session.post(
            f"https://api.zotero.org/users/{ZOTERO_USER_ID}/collections",
            headers={"Zotero-API-Key": ZOTERO_API_KEY, "Content-Type": "application/json"},
            json=[{"name": name}], timeout=15,
        )
        if r.status_code == 200:
            for v in r.json().get("successful", {}).values(): return v["key"]
        r2 = session.get(f"https://api.zotero.org/users/{ZOTERO_USER_ID}/collections?limit=100",
                         headers={"Zotero-API-Key": ZOTERO_API_KEY}, timeout=15)
        for col in r2.json():
            if col["data"]["name"] == name: return col["key"]
    except Exception as e:
        print(f"  [WARN] Collection: {e}")
    return None


def push_to_zotero(identifier: str, pdf_path: str | None, collection_key: str | None):
    cmd = [str(PYTHON), str(ZOTERO_PUSH), identifier, "--no-metadata"]
    if pdf_path: cmd.extend(["--pdf", pdf_path])
    if collection_key: cmd.extend(["--collection", collection_key])
    try:
        subprocess.run(cmd, capture_output=True, timeout=60)
    except Exception:
        pass


def update_report(report_path: Path, results: list[dict], topic: str, collection_key: str | None):
    text = report_path.read_text(encoding="utf-8")
    ok = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    lines = ["## 7. 下载状态", "", f"**下载统计**：成功 {len(ok)}/{len(results)} 篇", ""]
    if ok:
        lines.append(f"已下载（已入 Zotero 集合「{topic}」）：")
        for r in ok:
            fn = r.get("filename") or (Path(r["file"]).name if r.get("file") else "?")
            lines.append(f"- {r['identifier']} — {r['source']} → `{fn}`")
        lines.append("")
    if failed:
        lines.append("未下载：")
        for r in failed:
            lines.append(f"- {r['identifier']} — {r['error']}")
        lines.append("")
    if collection_key:
        lines.append(f"Zotero 集合: `{collection_key}` | 打开 Zotero → Sync 即可。")
    new_section = "\n".join(lines)
    if "## 7." in text:
        text = re.sub(r'## 7\..*?($|(?=\n## ))', new_section, text, flags=re.DOTALL)
    else:
        text += "\n\n" + new_section
    report_path.write_text(text, encoding="utf-8")
    print(f"\n报告已更新: {report_path}")


def main():
    parser = argparse.ArgumentParser(description="Batch download v3 (arxiv lib + scansci-pdf)")
    parser.add_argument("report", help="Survey Markdown report")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--skip-zotero", action="store_true")
    parser.add_argument("--parallel", type=int, default=PARALLEL)
    args = parser.parse_args()

    report_path = Path(args.report)
    if not report_path.exists(): die(f"Not found: {args.report}")

    dois, arxivs = extract_identifiers(report_path)
    print(f"Found {len(dois)} DOIs + {len(arxivs)} arXiv = {len(dois)+len(arxivs)} total")
    if args.dry_run:
        for d in dois: print(f"  DOI: {d}")
        for a in arxivs: print(f"  arXiv: {a}")
        return

    topic = get_survey_topic(report_path)
    print(f"\nSurvey: {topic}")
    collection_key = None
    if not args.skip_zotero:
        print("Zotero collection...")
        collection_key = create_zotero_collection(topic)
        if collection_key: print(f"  Key: {collection_key}")

    # arXiv first (fast), then DOIs (slow via Tor)
    tasks = [(download_arxiv, aid) for aid in arxivs] + [(download_doi, d) for d in dois]
    if args.limit > 0: tasks = tasks[:args.limit]

    print(f"\nDownloading {len(tasks)} papers ({args.parallel} parallel)...")
    results, done = [], 0
    with ThreadPoolExecutor(max_workers=args.parallel) as ex:
        futures = {ex.submit(fn, arg): arg for fn, arg in tasks}
        for future in as_completed(futures):
            r = future.result(); results.append(r); done += 1
            if r["success"] and not args.skip_zotero:
                push_to_zotero(r["identifier"], r.get("file"), collection_key)
            if done % 5 == 0 or done == len(tasks):
                ok = sum(1 for rr in results if rr["success"])
                print(f"  Progress: {done}/{len(tasks)}, {ok} OK")

    update_report(report_path, results, topic, collection_key)
    ok = sum(1 for r in results if r["success"])
    print(f"\n{'='*50}\nDone: {ok}/{len(tasks)} downloaded")
    if collection_key: print(f"Zotero: {topic} | Open Zotero → Sync")


if __name__ == "__main__":
    main()
