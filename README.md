# scansci-pdf → Zotero 推送工具

一键将 scansci-pdf 下载的论文推送到 Zotero 库，PDF 存入 `storage/<key>/` 和其他条目完全一致，不占云配额。

## 快速开始

```bash
# 下载论文
conda run -n markitdown scansci-pdf get 10.1038/nature12373

# 推送到 Zotero
python zotero_push.py 10.1038/nature12373

# Zotero 点 Sync 即可
```

## 环境依赖

- **Python 3.12+** (推荐 conda env)
- **scansci-pdf** v1.6.1 + 手动补丁
- **Zotero** 桌面版 + API Key
- **requests** (pip install requests)

## 安装

```bash
git clone https://github.com/<user>/scansci-pdf-zotero-tools.git
cd scansci-pdf-zotero-tools

# 安装依赖
pip install requests
```

## 配置

### 1. Zotero API

访问 https://www.zotero.org/settings/keys 创建密钥，记下 User ID。

填入 `~/.scansci-pdf/config.json`:

```json
{
  "zotero_api_key": "<KEY>",
  "zotero_library_id": "<USER_ID>",
  "zotero_library_type": "user"
}
```

### 2. Zotero 同步

**首选项 → 同步 → 取消勾选「同步附件文件」**

否则 PDF 上传云端会占 300MB 配额。

### 3. 打补丁

scansci-pdf v1.6.1 有少量 bug，需手动修复。详见:

- `patches/pdf_utils.md` — 追加两个函数
- `patches/zotero.md` — 修复 API 格式
- `patches/embedded_tor.md` — 更新 Tor 下载

## 工具用法

```bash
python zotero_push.py <DOI>                  # 推送论文
python zotero_push.py <DOI> --pdf <path>     # 指定 PDF
python zotero_push.py <DOI> --collection <key>  # 归类
python zotero_push.py --list-collections     # 查看集合列表
python zotero_push.py <DOI> --no-metadata    # 跳过元数据获取
```

## 工作原理

```
scansci-pdf get DOI
       │
       ▼
  ~/.scansci-pdf/papers/<paper>.pdf
       │
       ▼
  zotero_push.py DOI
       │
       ├── OpenAlex API ──→ 论文元数据（标题/作者/期刊）
       │
       ├── Zotero Web API ──→ 创建条目 + imported_file 附件
       │
       └── 本地复制 ──→ D:/Zoterodata/storage/<key>/<file>.pdf
                              │
                              ▼
                     Zotero Sync ──→ 条目出现，PDF 自动挂载
```

## 目录结构

```
scansci-pdf-zotero-tools/
├── README.md
├── zotero_push.py           # 主工具
├── patches/                 # scansci-pdf 补丁
│   ├── pdf_utils.md
│   ├── zotero.md
│   └── embedded_tor.md
├── config/                  # 配置模板
│   └── scansci-pdf-config.template.json
└── memory/                  # 搭建笔记
    └── setup-notes.md
```

## 重要说明

- **Zotero 关文件同步** — 否则 PDF 上传云端会超 300MB 限额
- **imported_file 模式** — PDF 在 `storage/<key>/` 下，和其他条目完全一样
- **推送后需 Sync** — 条目创建在服务器端，Zotero 同步后才本地可见
- **元数据来自 OpenAlex** — 自动获取标题/作者/期刊/卷期页
