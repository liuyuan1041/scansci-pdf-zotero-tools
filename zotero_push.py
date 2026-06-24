#!/usr/bin/env python3
"""
scansci-pdf -> Zotero 推送工具 (v3)

用法:
    python zotero_push.py <DOI>
    python zotero_push.py <DOI> --pdf <path>
    python zotero_push.py <DOI> --collection <key>
    python zotero_push.py --list-collections

工作原理:
    1. Web API 创建条目 + imported_file 附件
    2. PDF 复制到 D:/Zoterodata/storage/<att_key>/
    3. Zotero 同步后自动识别本地文件（文件同步已关闭，不上传云端）
"""

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import requests

CONFIG_PATH = Path(os.environ["USERPROFILE"]) / ".scansci-pdf" / "config.json"
PDF_SRC_DIR = Path(os.environ["USERPROFILE"]) / ".scansci-pdf" / "papers"
STORAGE_DIR = Path("D:/Zoterodata/storage")


def _load_config() -> dict:
    if not CONFIG_PATH.exists():
        die(f"Config not found: {CONFIG_PATH}")
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _get_creds(config: dict) -> tuple[str, str, str]:
    api_key = config.get("zotero_api_key", "")
    lib_id = config.get("zotero_library_id", "")
    lib_type = config.get("zotero_library_type", "user")
    if not api_key or not lib_id:
        die("Zotero API not configured")
    return api_key, f"{lib_type}s/{lib_id}", lib_id


def die(msg: str):
    print(f"[ERROR] {msg}", file=sys.stderr)
    sys.exit(1)


def api_session(api_key: str) -> requests.Session:
    s = requests.Session()
    s.trust_env = False
    s.headers.update({"Zotero-API-Key": api_key})
    return s


def fetch_metadata(doi: str) -> dict[str, Any] | None:
    try:
        r = requests.get(
            f"https://api.openalex.org/works/doi:{doi}",
            headers={"User-Agent": "zotero-push/3.0"},
            timeout=15,
        )
        if r.status_code != 200:
            return None
        data = r.json()
        meta: dict[str, Any] = {"DOI": doi, "url": f"https://doi.org/{doi}"}
        if title := data.get("title"):
            meta["title"] = title
        if pub_date := data.get("publication_date"):
            meta["date"] = pub_date[:4]
        authors = []
        for a in data.get("authorships", []):
            name = (a.get("author") or {}).get("display_name", "")
            if name:
                parts = name.rsplit(" ", 1)
                if len(parts) == 2:
                    authors.append({"creatorType": "author", "firstName": parts[0], "lastName": parts[1]})
                else:
                    authors.append({"creatorType": "author", "name": name})
        if authors:
            meta["creators"] = authors
        src = ((data.get("primary_location") or {}).get("source") or {})
        if src.get("display_name"):
            meta["publicationTitle"] = src["display_name"]
        for key in ("volume", "issue"):
            if data.get("biblio", {}).get(key):
                meta[key] = str(data["biblio"][key])
        biblio = data.get("biblio", {})
        if biblio.get("first_page") and biblio.get("last_page"):
            meta["pages"] = f'{biblio["first_page"]}-{biblio["last_page"]}'
        return meta
    except Exception as e:
        print(f"[WARN] Metadata fetch: {e}")
        return None


def find_pdf(doi: str, explicit_pdf: str | None = None) -> Path | None:
    if explicit_pdf:
        p = Path(explicit_pdf)
        return p if p.exists() else die(f"PDF not found: {explicit_pdf}")

    doi_slug = doi.replace("/", "_").replace("\\", "_")
    candidates = sorted(
        PDF_SRC_DIR.glob(f"*{doi_slug}*.pdf"),
        key=lambda p: p.stat().st_mtime, reverse=True,
    )
    if candidates:
        if candidates[0].stat().st_size < 500_000 and len(candidates) > 1:
            candidates.sort(key=lambda p: p.stat().st_size, reverse=True)
        return candidates[0]

    all_pdfs = sorted(PDF_SRC_DIR.glob("*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
    if all_pdfs:
        print(f"\nNo PDF matched DOI={doi}. Recent downloads:")
        for i, p in enumerate(all_pdfs[:10]):
            print(f"  [{i}] {p.name} ({p.stat().st_size/1024:.0f} KB)")
        choice = input("Pick number (Enter=skip): ").strip()
        if choice.isdigit() and 0 <= int(choice) < min(10, len(all_pdfs)):
            return all_pdfs[int(choice)]
    return None


def push(session: requests.Session, base_url: str, doi: str,
         pdf_path: Path, metadata: dict | None, collection: str | None) -> str:
    headers = {"Content-Type": "application/json"}

    # --- parent item ---
    item_data = (metadata or {}).copy()
    item_data.setdefault("itemType", "journalArticle")
    item_data.setdefault("DOI", doi)
    item_data.setdefault("url", f"https://doi.org/{doi}")
    if "title" not in item_data:
        item_data["title"] = doi

    r = session.post(f"{base_url}/items", headers=headers, json=[item_data], timeout=30)
    if r.status_code not in (200, 201):
        die(f"Create item failed: {r.status_code} {r.text[:200]}")
    parent_key = next(iter(r.json().get("successful", {}).values()), {}).get("key")
    if not parent_key:
        die("No item key returned")
    print(f"[OK] Item: {parent_key} - {item_data.get('title', doi)[:80]}")

    # --- attachment (imported_file, no upload) ---
    filename = pdf_path.name
    attachment = [{
        "itemType": "attachment",
        "linkMode": "imported_file",
        "contentType": "application/pdf",
        "filename": filename,
        "parentItem": parent_key,
    }]
    r2 = session.post(f"{base_url}/items", headers=headers, json=attachment, timeout=30)
    if r2.status_code not in (200, 201):
        print(f"[WARN] Attachment creation failed: {r2.status_code}")
        return parent_key
    att_key = next(iter(r2.json().get("successful", {}).values()), {}).get("key")
    if not att_key:
        print("[WARN] No attachment key")
        return parent_key

    # --- copy PDF to storage/<att_key>/ ---
    att_dir = STORAGE_DIR / att_key
    att_dir.mkdir(parents=True, exist_ok=True)
    dst = att_dir / filename
    shutil.copy2(pdf_path, dst)
    # Zotero fulltext cache directory
    (att_dir / ".zotero-ft-cache").mkdir(exist_ok=True)
    print(f"[OK] Attachment: {att_key} -> storage/{att_key}/{filename}")

    # --- collection ---
    if collection:
        r3 = session.post(
            f"{base_url}/collections/{collection}/items",
            headers=headers, json=[parent_key], timeout=30,
        )
        if r3.status_code in (200, 201, 204):
            print(f"[OK] Collection: {collection}")

    return parent_key


def list_collections(session, base_url):
    r = session.get(f"{base_url}/collections?limit=50", timeout=30)
    if r.status_code != 200:
        die(f"List failed: {r.status_code}")
    for col in r.json():
        d = col["data"]
        print(f"  {col['key']:10s}  ({d.get('items', 0):3d} items)  {d['name']}")


def _create_collection(session, base_url, name: str) -> str | None:
    """Create a Zotero collection and return its key."""
    try:
        r = session.post(
            f"{base_url}/collections",
            headers={"Content-Type": "application/json"},
            json=[{"name": name}],
            timeout=15,
        )
        if r.status_code == 200:
            result = r.json()
            for v in result.get("successful", {}).values():
                return v["key"]
        # Check if it already exists
        r2 = session.get(f"{base_url}/collections?limit=100", timeout=15)
        for col in r2.json():
            if col["data"]["name"] == name:
                return col["key"]
    except Exception as e:
        print(f"[WARN] Collection creation failed: {e}")
    return None


def main():
    parser = argparse.ArgumentParser(description="scansci-pdf -> Zotero push v3")
    parser.add_argument("doi", nargs="?", help="Paper DOI")
    parser.add_argument("--pdf", help="PDF path")
    parser.add_argument("--collection", help="Target collection key")
    parser.add_argument("--create-collection", help="Create a new collection by name and use it")
    parser.add_argument("--list-collections", action="store_true")
    parser.add_argument("--no-metadata", action="store_true")
    args = parser.parse_args()

    config = _load_config()
    api_key, lib_path, lib_id = _get_creds(config)
    base_url = f"https://api.zotero.org/{lib_path}"
    session = api_session(api_key)

    if args.list_collections:
        print("Zotero collections:")
        list_collections(session, base_url)
        return

    if not args.doi:
        parser.print_help()
        die("Please provide a DOI")

    doi = args.doi.strip()
    print(f"DOI: {doi}")

    # Handle --create-collection
    collection_key = args.collection
    if args.create_collection and not collection_key:
        collection_key = _create_collection(session, base_url, args.create_collection)
        if collection_key:
            print(f"[OK] Collection: {args.create_collection} ({collection_key})")

    pdf_path = find_pdf(doi, args.pdf)
    if not pdf_path:
        die("No PDF found. Use --pdf to specify.")
    print(f"PDF: {pdf_path} ({pdf_path.stat().st_size/1024:.0f} KB)")

    metadata = None
    if not args.no_metadata:
        print("Fetching metadata...", end=" ", flush=True)
        metadata = fetch_metadata(doi)
        print("OK" if metadata else "not found")

    item_key = push(session, base_url, doi, pdf_path, metadata, collection_key)

    print(f"\n[OK] Done! Key: {item_key}")
    print(f"     Open Zotero and click Sync to see the item.")
    print(f"     https://www.zotero.org/ly0810/items/{item_key}")


if __name__ == "__main__":
    main()
