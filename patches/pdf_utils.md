# is_suspicious_pdf / suspicious_pdf — 补丁

应用到: `D:\Miniconda3\envs\markitdown\Lib\site-packages\scansci_pdf\pdf_utils.py`

在 `def dedupe(items: Any) -> list[str]:` 之前插入以下代码：

```python
def is_suspicious_pdf(path: Path) -> bool:
    """Return True if the PDF looks like a preview/cover page, not full text."""
    try:
        size = path.stat().st_size
        # < 50 KB is almost certainly a 1-2 page preview or cover sheet
        if size < 50_000:
            return True
        # Count pages in the PDF
        with path.open("rb") as fh:
            content = fh.read()
        page_count = content.count(b"/Type /Page") + content.count(b"/Type/Page")
        if page_count <= 2 and size < 200_000:
            return True
    except OSError:
        return False
    return False


def suspicious_pdf(doi: str, path: Path, source: str) -> dict[str, Any]:
    """Build a failure result for a suspicious PDF."""
    return fail(
        doi,
        reason="PDF appears to be a preview/cover page, not full text",
        extra={"source": source, "file": str(path)},
        error_type="suspicious_pdf",
        action="retry_with_other_sources",
    )
```
