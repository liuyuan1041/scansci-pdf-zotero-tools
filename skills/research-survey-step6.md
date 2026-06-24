# research-survey 第 6 步：自动下载与入库

### 第 6 步：自动下载与入库

**目标**：将报告中列出的所有论文自动下载 PDF，并推送到 Zotero。

#### 6.1 提取 DOI 列表

从生成的报告中提取所有 DOI 和 arXiv 编号：

```
扫描规则：
- DOI 格式：10.xxxx/xxxxx 或 https://doi.org/10.xxxx/xxxxx
- arXiv 格式：arXiv:xxxx.xxxxx 或 arxiv.org/abs/xxxx.xxxxx
- 搜索位置：§2 代表论文、§5 参考来源、以及报告中任何带链接的论文
- 去重：同一 DOI 只下载一次
```

#### 6.2 批量下载

对提取到的每个标识符，执行：

```bash
conda run -n markitdown scansci-pdf get <DOI或arXiv>
```

**并行策略**：

| 论文数量 | 策略 |
|---------|------|
| <=5 篇 | 逐篇下载 |
| 6-20 篇 | 2-3 篇并行 |
| 20+ 篇 | 分 3 批，每批 5 篇并行 |

**超时与容错**：
- 单篇超时 180 秒
- 下载失败的记录原因（付费墙/未收录/超时/网络错误）
- 即使部分失败，继续推进已成功的

#### 6.3 创建 Zotero 集合

在 Zotero 中创建与调研主题同名的集合：

```bash
python -c "
import requests
api_key = 'bpjR4oQ3yAWZUaYLw6b3eZfV'
session = requests.Session(); session.trust_env = False
session.headers['Zotero-API-Key'] = api_key
r = session.post('https://api.zotero.org/users/10257882/collections',
    headers={'Content-Type': 'application/json'},
    json=[{'name': '{调研主题}'}], timeout=10)
print('Collection key:', r.json()['successful']['0']['key'])
"
```

记录返回的 collection key。

#### 6.4 推送到 Zotero

对每个成功下载的论文（可同时指定集合）：

```bash
D:/Miniconda3/envs/markitdown/python.exe zotero_push.py <DOI> --collection <collection_key>
```

推送后 PDF 存入 `D:/Zoterodata/storage/<key>/`（imported_file 模式，不占云配额）。

> 也可用 `batch_download_survey.py` 一键完成 §6.1-6.4 全流程：
> ```bash
> D:/Miniconda3/envs/markitdown/python.exe E:/tmp/batch_download_survey.py <report.md>
> ```

#### 6.5 更新报告

下载完成后更新 Markdown 报告：

1. **更新论文条目**：将论文行中的 `[本地 PDF](相对路径)` 替换为实际 PDF 文件名
   ```
   - 论文标题 — 作者, 年份 · [DOI](url) · [PDF](Kucsko_2013_Nanometre.pdf)
   ```

2. **更新 §7 未下载**：
   ```
   ## 7. 下载状态
   
   **下载统计**：成功 X/总共 Y 篇
   
   ✅ 已下载（已入 Zotero 集合「{调研主题}」）：
   - 论文标题 — 来源：OpenAlexOA
   - 论文标题 — 来源：Sci-Hub
   - ...
   
   ❌ 未下载：
   - 论文标题 — 原因：付费墙 (Elsevier)
   - 论文标题 — 原因：Sci-Hub 未收录
   - ...
   ```

3. **Zotero 入口**：
   ```
   在 Zotero 中打开集合「{调研主题}」即可浏览所有已下载论文。
   同步后条目自动出现（Zotero → 点击 Sync）。
   ```

#### 6.6 依赖工具

本步骤依赖以下工具（需预先配置）：

| 工具 | 位置 | 用途 |
|------|------|------|
| scansci-pdf | conda env `markitdown` | 下载论文 PDF |
| zotero_push.py | `E:	mp\zotero_push.py` | 推送到 Zotero |
| zotero_push 仓库 | https://github.com/liuyuan1041/scansci-pdf-zotero-tools | 补丁+文档 |

> 如果这些工具未配置，第 6 步降级为：提取 DOI 列表，在 §7 中列出 DOI，提醒用户手动下载。

