# embedded_tor.py — Tor 下载 URL 过期

应用到: `D:\Miniconda3\envs\markitdown\Lib\site-packages\scansci_pdf\embedded_tor.py`

## 问题

`TOR_VERSION = "14.0.4"` 已过期，且 URL 格式已变化：
- 旧: `https://dist.torproject.org/tor-expert-bundle-14.0.4-windows-x86_64.zip`
- 新: `https://dist.torproject.org/torbrowser/15.0.16/tor-expert-bundle-windows-x86_64-15.0.16.tar.gz`

`.zip` 变为 `.tar.gz`，路径结构也不同。

## 手动修复 (推荐)

直接下载正确版本的 Tor 并解压到 `~/.scansci-pdf/tor/`：

```bash
# 通过代理下载（国内需要）
curl -x http://127.0.0.1:7890 -L \
  "https://dist.torproject.org/torbrowser/15.0.16/tor-expert-bundle-windows-x86_64-15.0.16.tar.gz" \
  -o tor.tar.gz

# 解压
tar -xzf tor.tar.gz -C ~/.scansci-pdf/tor/
```

解压后确保 `~/.scansci-pdf/tor/tor/tor.exe` 存在。

## 代码修复

如需彻底修复代码中的自动下载逻辑：

```python
# 第 43 行
TOR_VERSION = "15.0.16"

# _download_url 函数需重写 URL 格式
# 旧: f"tor-expert-bundle-{TOR_VERSION}-windows-x86_64.zip"
# 新: f"torbrowser/{TOR_VERSION}/tor-expert-bundle-windows-x86_64-{TOR_VERSION}.tar.gz"
```
