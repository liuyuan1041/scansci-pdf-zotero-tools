#!/usr/bin/env python3
"""
research-survey 联动脚本：从调研报告中提取 DOI，批量下载并推送 Zotero。

用法:
    python batch_download_survey.py <report.md> [--dry-run]

工作原理:
    1. 解析 Markdown 报告，提取所有 DOI / arXiv 编号
    2. 逐篇调用 scansci-pdf 下载
    3. 在 Zotero 中创建与调研主题同名的集合
    4. 逐篇推送到 Zotero（归入该集合）
    5. 更新报告：替换 PDF 路径、更新 §7 下载状态
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import requests

# ---- 配置 ----
SCANSCI_PDF_ENV = "markitdown"
ZOTERO_PUSH = Path("E:/tmp/zotero_push.py")
PYTHON = Path("D:/Miniconda3/envs/markitdown/python.exe")
ZOTERO_API_KEY = "bpjR4oQ3yAWZUaYLw6b3eZfV"
ZOTERO_USER_ID = "10257882"
PDF_SRC_DIR = Path(os.environ["USERPROFILE"]) / ".scansci-pdf" / "papers"


def die(msg: str):
    print(f"[ERROR] {msg}", file=sys.stderr)
    sys.exit(1)


def extract_identifiers(report_path: Path) -> list[str]:
    """从报告 Markdown 中提取所有 DOI 和 arXiv 编号，去重返回。"""
    text = report_path.read_text(encoding="utf-8")

    ids = set()

    # DOI patterns
    doi_patterns = [
        r'doi\.org/(10\.\d{4,}/[^\s"\')]+)',  # https://doi.org/10.xxxx/xxx
        r'DOI[:\s]*(10\.\d{4,}/[^\s"\')]+)',    # DOI: 10.xxxx/xxx
        r'(?:^|\s)(10\.\d{4,}/[^\s"\')]{5,})',  # bare 10.xxxx/xxx
    ]
    for pat in doi_patterns:
        for m in re.finditer(pat, text, re.IGNORECASE):
            doi = m.group(1).rstrip(".,;:")
            if len(doi) > 10:
                ids.add(doi)

    # arXiv patterns
    arxiv_patterns = [
        r'arxiv\.org/abs/(\d{4}\.\d{4,5})',  # arxiv.org/abs/xxxx.xxxxx
        r'arxiv:(\d{4}\.\d{4,5})',            # arXiv:xxxx.xxxxx
    ]
    for pat in arxiv_patterns:
        for m in re.finditer(pat, text, re.IGNORECASE):
            ids.add(m.group(1))

    return sorted(ids)


def get_survey_topic(report_path: Path) -> str:
    """从报告文件名或 # 标题推断调研主题。"""
    text = report_path.read_text(encoding="utf-8")
    # Try to find first H1 heading
    m = re.search(r'^#\s+(.+)$', text, re.MULTILINE)
    if m:
        return m.group(1).strip()
    # Fallback: use filename without extension
    return report_path.stem


def download_paper(identifier: str, timeout: int = 180) -> dict:
    """下载单篇论文。返回 {success, file, source, error}。"""
    print(f"  Downloading {identifier}...", end=" ", flush=True)
    start = time.time()
    try:
        result = subprocess.run(
            ["conda", "run", "-n", SCANSCI_PDF_ENV, "scansci-pdf", "get", identifier],
            capture_output=True, text=True, timeout=timeout, encoding="utf-8",
        )
        elapsed = time.time() - start
        output = result.stdout + result.stderr

        # Parse output for success/file
        if "OK:" in output:
            # Extract file path
            m = re.search(r'OK:\s*(.+\.pdf)', output)
            filepath = m.group(1) if m else ""
            # Extract source
            m2 = re.search(r'Source:\s*(\S+)', output)
            source = m2.group(1) if m2 else "unknown"
            print(f"OK ({source}, {elapsed:.0f}s)")
            return {"success": True, "file": filepath, "source": source}
        else:
            # Extract error reason
            reason = "unknown"
            if "all domains failed" in output:
                reason = "Sci-Hub unavailable"
            elif "not found" in output.lower():
                reason = "not found"
            elif "timeout" in output.lower():
                reason = "timeout"
            elif "FAILED" in output:
                m = re.search(r'FAILED[:\s]*(\S.*)', output)
                reason = m.group(1).strip() if m else "download failed"
            print(f"FAIL ({reason}, {elapsed:.0f}s)")
            return {"success": False, "error": reason}
    except subprocess.TimeoutExpired:
        print(f"TIMEOUT ({timeout}s)")
        return {"success": False, "error": "timeout"}
    except Exception as e:
        print(f"ERROR ({e})")
        return {"success": False, "error": str(e)}


def create_zotero_collection(name: str) -> str | None:
    """创建 Zotero 集合并返回 key。"""
    try:
        session = requests.Session()
        session.trust_env = False
        r = session.post(
            f"https://api.zotero.org/users/{ZOTERO_USER_ID}/collections",
            headers={
                "Zotero-API-Key": ZOTERO_API_KEY,
                "Content-Type": "application/json",
            },
            json=[{"name": name}],
            timeout=15,
        )
        if r.status_code == 200:
            result = r.json()
            for v in result.get("successful", {}).values():
                return v["key"]
        # Collection might already exist, try to find it
        r2 = session.get(
            f"https://api.zotero.org/users/{ZOTERO_USER_ID}/collections?limit=100",
            headers={"Zotero-API-Key": ZOTERO_API_KEY},
            timeout=15,
        )
        for col in r2.json():
            if col["data"]["name"] == name:
                return col["key"]
    except Exception as e:
        print(f"  [WARN] Collection creation failed: {e}")
    return None


def push_to_zotero(doi: str, collection_key: str | None = None) -> bool:
    """调用 zotero_push.py 推送论文。"""
    cmd = [str(PYTHON), str(ZOTERO_PUSH), doi]
    if collection_key:
        cmd.extend(["--collection", collection_key])
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60, encoding="utf-8")
        output = result.stdout + result.stderr
        if "[OK] Done!" in output:
            print(f"    -> Zotero OK")
            return True
        else:
            print(f"    -> Zotero FAIL: {output.strip()[-200:]}")
            return False
    except Exception as e:
        print(f"    -> Zotero ERROR: {e}")
        return False


def update_report(report_path: Path, results: list[dict], topic: str, collection_key: str | None):
    """更新报告的 §7 下载状态。"""
    text = report_path.read_text(encoding="utf-8")

    success_count = sum(1 for r in results if r["success"])
    total = len(results)
    failed = [r for r in results if not r["success"]]

    # Build new §7 content
    lines = ["## 7. 下载状态", "",
             f"**下载统计**：成功 {success_count}/{total} 篇", ""]

    if success_count > 0:
        lines.append(f"✅ 已下载（已入 Zotero 集合「{topic}」）：")
        for r in results:
            if r["success"]:
                fname = Path(r["file"]).name if r["file"] else "?"
                lines.append(f"- {r['identifier']} — 来源：{r['source']} → `{fname}`")
        lines.append("")

    if failed:
        lines.append("❌ 未下载：")
        for r in failed:
            lines.append(f"- {r['identifier']} — 原因：{r['error']}")
        lines.append("")

    if collection_key:
        lines.append(f"Zotero 集合 key: `{collection_key}`")
        lines.append("在 Zotero 中点击 Sync 即可看到所有已下载论文。")
    else:
        lines.append("Zotero 集合未创建（API 不可用），请手动导入 PDF。")

    new_section = "\n".join(lines)

    # Replace existing §7 or append
    if "## 7." in text:
        # Replace from "## 7." to next "## " or end
        text = re.sub(r'## 7\..*?($|(?=\n## ))', new_section, text, flags=re.DOTALL)
    else:
        text += "\n\n" + new_section

    report_path.write_text(text, encoding="utf-8")
    print(f"\nReport updated: {report_path}")


def main():
    parser = argparse.ArgumentParser(description="Batch download papers from survey report")
    parser.add_argument("report", help="Path to survey Markdown report")
    parser.add_argument("--dry-run", action="store_true", help="Only extract DOIs, don't download")
    parser.add_argument("--limit", type=int, default=0, help="Max papers to download (0=all)")
    parser.add_argument("--skip-zotero", action="store_true", help="Skip Zotero push")
    args = parser.parse_args()

    report_path = Path(args.report)
    if not report_path.exists():
        die(f"Report not found: {args.report}")

    # 1. Extract identifiers
    identifiers = extract_identifiers(report_path)
    print(f"Found {len(identifiers)} unique identifiers:")
    for i, ident in enumerate(identifiers):
        print(f"  [{i}] {ident}")

    if args.dry_run:
        print("\n[Dry run] No downloads performed.")
        return

    if args.limit > 0:
        identifiers = identifiers[:args.limit]
        print(f"\nLimited to {args.limit} papers.")

    # 2. Get survey topic and create Zotero collection
    topic = get_survey_topic(report_path)
    print(f"\nSurvey topic: {topic}")

    collection_key = None
    if not args.skip_zotero:
        print("Creating Zotero collection...")
        collection_key = create_zotero_collection(topic)
        if collection_key:
            print(f"  Collection key: {collection_key}")
        else:
            print("  Collection creation failed, will push without collection.")

    # 3. Download each paper
    results = []
    for ident in identifiers:
        result = download_paper(ident)
        result["identifier"] = ident
        results.append(result)

        # 4. Push to Zotero if successful
        if result["success"] and not args.skip_zotero and collection_key:
            push_to_zotero(ident, collection_key)
        elif result["success"] and not args.skip_zotero:
            push_to_zotero(ident)  # push without collection

        time.sleep(1)  # Rate limit

    # 5. Update report
    update_report(report_path, results, topic, collection_key)

    # Summary
    success = sum(1 for r in results if r["success"])
    print(f"\n{'='*50}")
    print(f"Done: {success}/{len(results)} papers downloaded")
    if collection_key:
        print(f"Zotero collection: {topic}")
        print("Open Zotero and click Sync to see all papers.")


if __name__ == "__main__":
    main()
