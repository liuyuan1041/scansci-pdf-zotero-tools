# zotero.py — 三处修复

应用到: `D:\Miniconda3\envs\markitdown\Lib\site-packages\scansci_pdf\zotero.py`

---

## Bug 1: POST 格式错误（两处）

Zotero API 期望 JSON 数组 `[{...}]`，而非 `{"items": [...]}`。

```python
# 第 67 行: push_to_zotero 中的条目创建
# 错误:
json={"items": [item_data]}
# 正确:
json=[item_data]
```

```python
# 第 167 行: _upload_attachment 中的附件创建
# 错误:
json={"items": [attachment_data]}
# 正确:
json=[attachment_data]
```

---

## Bug 2: Key 提取错误（两处）

Zotero API 返回格式为 `{"successful": {"0": {"key": "XXX"}}}`，
`list(...keys())[0]` 返回的是索引 `"0"` 而非真实 key。

```python
# 第 77 行: push_to_zotero
# 错误:
zotero_key = list(result["successful"].keys())[0] if result["successful"] else None
# 正确:
zotero_key = next(iter(result["successful"].values()), {}).get("key") if result["successful"] else None
```

```python
# 第 175 行: _upload_attachment
# 错误:
att_key = list(result.get("successful", {}).keys())[0] if result.get("successful") else None
# 正确:
att_key = next(iter(result.get("successful", {}).values()), {}).get("key") if result.get("successful") else None
```

---

## Bug 3: linkMode 错误

```python
# 第 157 行: _upload_attachment
# 错误:
"linkMode": "imported"
# 正确:
"linkMode": "imported_file"
```
