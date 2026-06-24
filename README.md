# Research Pipeline

**调研 → 搜索 → 整理 → 下载 → 入库** 完整学术论文管线。

从技术调研到 Zotero 文献库，一条命令走通。

## 快速开始

```bash
# 方式一：单篇论文下载 + 入库
scansci-pdf get 10.1038/nature12373
python zotero_push.py 10.1038/nature12373

# 方式二：调研报告 → 全自动下载
python batch_download_survey.py report.md

# 方式三：AI 技能联动（推荐）
# 在 Reasonix 中运行 /research-survey 云掩膜填充方法
# 报告生成后自动执行下载入库
```

## 管线组成

```
┌──────────────────────────────────────────────────────────────────┐
│                       Research Pipeline                           │
│                                                                   │
│   research-survey           scansci-pdf          Zotero           │
│   ┌──────────────┐       ┌──────────────┐    ┌──────────────┐    │
│   │ 搜索         │       │ OpenAlex OA  │    │ 条目 + PDF   │    │
│   │ 分类         │  DOI  │ Sci-Hub      │───▶│ storage/<k>/ │    │
│   │ 整理         │──────▶│ Unpaywall    │    │ 集合归类     │    │
│   │ 生成报告     │       │ Publisher    │    │ 本地不占配额 │    │
│   └──────────────┘       └──────────────┘    └──────────────┘    │
│                                                                   │
│   搜索 → 整理 → 下载 → 存储，一条命令走通                            │
└──────────────────────────────────────────────────────────────────┘
```

## 工具

### zotero_push.py

单篇论文推送到 Zotero，PDF 存入 `storage/<key>/`（imported_file 模式）。

```bash
python zotero_push.py 10.1038/nature12373
python zotero_push.py 10.xxxx/xxxxx --create-collection "云掩膜填充"
python zotero_push.py --list-collections
```

### batch_download_survey.py

从调研报告中提取所有 DOI，批量下载并入库。

```bash
python batch_download_survey.py report.md
python batch_download_survey.py report.md --dry-run
python batch_download_survey.py report.md --limit 5
```

## 技能联动

### research-survey

AI 调研技能已接入下载管线。详见 `skills/research-survey-step6.md`。

```
/research-survey 云掩膜填充方法
  → 搜索 4 渠道 × N 查询词
  → 分类、去重、分析
  → 生成结构化报告（7 章）
  → 提取 DOI → 批量下载 → Zotero 入库
```

## 环境搭建

```bash
# 1. 安装
conda create -n markitdown python=3.12
conda activate markitdown
pip install scansci-pdf requests

# 2. 打补丁（详见 patches/）
#    pdf_utils.md / zotero.md / embedded_tor.md

# 3. 配置 Zotero API
#    https://www.zotero.org/settings/keys
#    填入 ~/.scansci-pdf/config.json

# 4. Zotero 首选项 → 同步 → 关闭文件同步（不占云配额）
```

详见 `memory/setup-notes.md`。

## 目录

```
research-pipeline/
├── README.md
├── zotero_push.py                # 单篇推送
├── batch_download_survey.py      # 批量下载（调研联动）
├── patches/                      # scansci-pdf 补丁
│   ├── pdf_utils.md
│   ├── zotero.md
│   └── embedded_tor.md
├── config/
│   └── scansci-pdf-config.template.json
├── skills/
│   └── research-survey-step6.md  # 调研第 6 步规范
└── memory/
    └── setup-notes.md            # 搭建笔记
```

## 运行环境

| 组件 | 位置 |
|------|------|
| Python | `D:/Miniconda3/envs/markitdown/python.exe` |
| scansci-pdf | conda env `markitdown` |
| Zotero 数据 | `D:/Zoterodata/` |
| PDF 输出 | `D:/Zoterodata/storage/<key>/` |
