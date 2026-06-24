# scansci-pdf → Zotero 工具集

一键下载论文 + 推送 Zotero + 调研报告联动的完整工作流。

## 工具

### 1. zotero_push.py — 单篇推送

```bash
python zotero_push.py 10.1038/nature12373
python zotero_push.py 10.xxxx/xxxxx --pdf <path>
python zotero_push.py 10.xxxx/xxxxx --create-collection "云掩膜填充"
python zotero_push.py --list-collections
```

### 2. batch_download_survey.py — 批量下载（调研联动）

```bash
# 从调研报告中提取 DOI，批量下载 + 入 Zotero
python batch_download_survey.py report.md

# 预览模式
python batch_download_survey.py report.md --dry-run

# 限制数量
python batch_download_survey.py report.md --limit 5
```

## 技能联动

### research-survey

调研技能已接入下载管线。做完技术调研后自动执行第 6 步：

```
调研报告 → 提取 DOI → scansci-pdf 下载 → Zotero 入库 → 更新报告 §7
```

技能文件位置：`~/.agents/skills/research-survey/SKILL.md`

联动方式：
1. 技能执行第 5 步（生成报告）后自动触发第 6 步
2. 也可手动运行 `batch_download_survey.py report.md`
3. 论文归入与调研主题同名的 Zotero 集合

参见 `skills/research-survey-step6.md` — 第 6 步完整规范。

## 环境搭建

### 前置条件

```bash
# 1. 安装 scansci-pdf
conda create -n markitdown python=3.12
conda activate markitdown
pip install scansci-pdf requests

# 2. 打补丁（详见 patches/）
#    - pdf_utils.md: 追加 is_suspicious_pdf / suspicious_pdf
#    - zotero.md: 修复 API 格式 / key 提取 / linkMode
#    - embedded_tor.md: 手动下载 Tor 15.0.16

# 3. 配置 Zotero API
#    访问 https://www.zotero.org/settings/keys 创建密钥
#    填入 ~/.scansci-pdf/config.json:
#    {
#      "zotero_api_key": "<KEY>",
#      "zotero_library_id": "<USER_ID>",
#      "zotero_library_type": "user",
#      "network_proxy": "http://127.0.0.1:7890",
#      "use_tor_for_scihub": false
#    }

# 4. Zotero 同步设置
#    首选项 → 同步 → 取消勾选「同步附件文件」
#    （PDF 只存本地 storage/<key>/，不占 300MB 云配额）
```

### 运行环境

| 组件 | 位置 |
|------|------|
| Python | `D:/Miniconda3/envs/markitdown/python.exe` |
| scansci-pdf | conda env `markitdown` |
| zotero_push.py | 本仓库 |
| batch_download_survey.py | 本仓库 |
| Zotero 数据 | `D:/Zoterodata/` |
| scansci-pdf 输出 | `~/.scansci-pdf/papers/` |

## 完整工作流

```
┌─────────────────────────────────────────────────────┐
│  调研流程                                              │
│  research-survey → 报告.md (含 DOI 列表)               │
└────────────────────────┬────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────┐
│  batch_download_survey.py report.md                  │
│  ├── 提取所有 DOI / arXiv                             │
│  ├── scansci-pdf get <DOI>  (逐篇下载)               │
│  ├── zotero_push.py --create-collection             │
│  └── zotero_push.py <DOI> --collection <key>        │
└────────────────────────┬────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────┐
│  Zotero                                               │
│  PDF 在 D:/Zoterodata/storage/<key>/                 │
│  条目归入调研主题集合                                    │
│  点击 Sync 即可浏览                                    │
└─────────────────────────────────────────────────────┘
```

## 目录结构

```
scansci-pdf-zotero-tools/
├── README.md
├── zotero_push.py                # 单篇推送工具
├── batch_download_survey.py      # 批量下载（调研联动）
├── patches/                      # scansci-pdf 补丁
│   ├── pdf_utils.md
│   ├── zotero.md
│   └── embedded_tor.md
├── config/
│   └── scansci-pdf-config.template.json
├── skills/
│   └── research-survey-step6.md  # 调研技能第 6 步规范
└── memory/
    └── setup-notes.md            # 完整搭建笔记
```

## 已知问题

- scansci-pdf MCP 服务连接不稳定，CLI 正常
- Sci-Hub 需 Tor（国内），torproject.org 需代理下载
- Zotero 云存储 300MB 限额，关闭文件同步后不影响
- conda run 不支持多行 inline Python（需写外部脚本）
