# Free Proxy Fetcher

一个轻量级的 Python CLI 工具，用于从多个来源抓取免费代理，验证其可用性（含 IP 真实性校验），并管理代理池，适合用于爬虫场景。

## 功能特性

- **多源抓取**：16 个国内外代理源，单次可获取数万个代理
- **多协议支持**：HTTP / HTTPS / SOCKS4 / SOCKS5
- **异步验证**：基于 asyncio + httpx 的高并发代理测试
- **IP 真实性校验**：通过多个 IP 查询服务确认代理确实改变了出口 IP
- **代理池管理**：JSON 持久化存储，支持增删查改、导出等操作
- **Rich CLI**：美观的终端界面，进度条和彩色表格输出

## 代理来源

| 类型 | 来源 |
|------|------|
| 国际 | FreeProxyList, SSLProxies, USProxy, SocksProxy, ProxyScrape, Geonode, PubProxy, OpenProxyList, Fate0, SpysOne, FreeProxyWorld, ProxyListPlus |
| 国内 | IP3366, 快代理(Kuaidaili), 89ip |
| GitHub 聚合 | 19 个 GitHub Raw URL（覆盖 HTTP/HTTPS/SOCKS4/SOCKS5） |

## 安装

```bash
git clone https://github.com/yourusername/free-proxy-fetcher.git
cd free-proxy-fetcher
pip install -r requirements.txt
```

## 使用方法

### 抓取并验证代理

```bash
# 基本用法
python main.py fetch

# 自定义超时和并发数
python main.py fetch --timeout 20 --concurrent 100

# 使用自定义测试 URL
python main.py fetch --test-url "https://api.ipify.org"
```

### 查看代理池

```bash
# 列出所有代理
python main.py list

# 仅显示可用代理
python main.py list --valid-only

# 按协议过滤
python main.py list --protocol http
```

### 统计信息

```bash
python main.py stats
```

### 获取代理

```bash
# 随机获取一个可用代理
python main.py get

# 指定协议
python main.py get --protocol https

# 获取速度最快的前 N 个
python main.py best -n 10
```

### 重新验证

```bash
python main.py validate --timeout 15 --concurrent 50
```

### 清理失效代理

```bash
python main.py prune --max-fail 5
```

### 导出代理

```bash
# 导出为 TXT
python main.py export --format txt -o proxies.txt

# 导出为 CSV
python main.py export --format csv -o proxies.csv

# 仅导出可用代理
python main.py export --format json --valid-only -o proxies.json
```

### 清空代理池

```bash
python main.py clear
```

## 配置说明

编辑 `config.py` 可自定义以下选项：

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `TEST_URLS` | 13 个 IP 查询服务 | 用于验证代理是否可用的测试 URL |
| `VERIFY_IP` | `True` | 是否校验代理出口 IP 与本机 IP 不同 |
| `TEST_TIMEOUT` | `15` | 单次验证超时（秒） |
| `MAX_CONCURRENT` | `50` | 最大并发验证数 |
| `SCHEDULE_INTERVAL` | `1800` | 定时刷新间隔（秒） |

## IP 查询服务

内置 13 个 IP 查询端点，自动 fallback：

- `ipinfo.io` (JSON)
- `icanhazip.com` (纯文本)
- `api.ipify.org` (JSON)
- `checkip.amazonaws.com` (纯文本)
- `ifconfig.me` (纯文本)
- `api.seeip.org` (JSON)
- `ipwho.is` (JSON)
- `api.my-ip.io` (JSON)
- `whatismyip.akamai.com` (纯文本)
- `bot.whatismyipaddress.com` (纯文本)
- `eth0.me` (纯文本)
- `myip.dnsomatic.com` (纯文本)
- `ip.tyk.nu` (纯文本)

## 项目结构

```
free-proxy-fetcher/
├── main.py           # CLI 入口，命令解析与展示
├── config.py         # 配置文件
├── sources.py        # 代理源定义（16 个源类）
├── validator.py      # 代理验证器（含 IP 真实性校验）
├── pool.py           # 代理池管理（JSON 持久化）
├── requirements.txt  # 依赖
├── pyproject.toml    # 项目元数据
├── LICENSE           # MIT 许可证
└── data/             # 代理数据存储目录
    └── .gitkeep
```

## 依赖

- [httpx](https://github.com/encode/httpx) - 异步 HTTP 客户端
- [beautifulsoup4](https://www.crummy.com/software/BeautifulSoup/) - HTML 解析
- [lxml](https://lxml.de/) - XML/HTML 解析引擎
- [fake-useragent](https://github.com/hellysmile/fake-useragent) - 随机 User-Agent
- [rich](https://github.com/Textualize/rich) - 终端美化输出

## 许可证

[MIT License](LICENSE)
