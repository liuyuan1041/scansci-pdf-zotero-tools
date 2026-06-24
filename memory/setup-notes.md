# 环境搭建笔记

## 运行环境

- **OS**: Windows 10
- **Python**: 3.12.13 (conda env: `markitdown`)
- **scansci-pdf**: v1.6.1 (需手动打补丁)
- **Zotero**: 桌面版 9.0.5, 数据目录 `D:\Zoterodata`

## 安装

```bash
# 创建 conda 环境
conda create -n markitdown python=3.12 -y
conda activate markitdown

# 安装 scansci-pdf
pip install scansci-pdf

# 如果在中国大陆，配置代理
pip config set global.proxy http://127.0.0.1:7890
```

## 打补丁

参考 `patches/` 目录下的三个补丁文件，手动修改对应的 Python 源文件：

1. **pdf_utils.md** — 添加 `is_suspicious_pdf` / `suspicious_pdf` 函数
2. **zotero.md** — 修复 API 调用格式、key 提取、linkMode
3. **embedded_tor.md** — 手动下载 Tor 15.0.16

文件位置都在 `%CONDA_PREFIX%/Lib/site-packages/scansci_pdf/`

## Zotero API 配置

1. 访问 https://www.zotero.org/settings/keys 创建 API Key
2. 获取 User ID（页面显示的纯数字）
3. 填入 `~/.scansci-pdf/config.json`

## Zotero 同步设置

**重要**: 在 Zotero → 首选项 → 同步 → 取消勾选「同步附件文件」
这样 PDF 只存本地，不占 300MB 云配额。

## Tor (可选)

国内访问 Sci-Hub 需要 Tor。手动下载并解压到 `~/.scansci-pdf/tor/`，
确保 `tor/tor.exe` 存在即可。详见 `patches/embedded_tor.md`。

## 工作流

```bash
# 1. 下载论文
conda run -n markitdown scansci-pdf get 10.xxxx/xxxxx

# 2. 推送到 Zotero
D:/Miniconda3/envs/markitdown/python.exe zotero_push.py 10.xxxx/xxxxx

# 3. Zotero 同步即可看到
```

## 已知问题

- scansci-pdf MCP 服务连接不稳定，建议用 CLI (`scansci-pdf get`)
- conda run 不支持多行 Python 脚本（用外部 .py 文件）
- Zotero 云存储 300MB 限额，关闭文件同步后不影响
- linked_file vs imported_file: imported_file 是正常模式（文件在 storage/<key>/ 下）
