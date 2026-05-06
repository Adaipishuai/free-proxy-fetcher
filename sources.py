import re
import json
import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from typing import List, Optional

import httpx
from bs4 import BeautifulSoup
from fake_useragent import UserAgent

logger = logging.getLogger(__name__)
ua = UserAgent()


@dataclass
class ProxyInfo:
    host: str
    port: int
    protocol: str = "http"
    anonymity: str = ""
    country: str = ""
    source: str = ""
    speed: float = 0.0
    last_verified: float = 0.0
    success_count: int = 0
    fail_count: int = 0
    proxy_ip: str = ""

    @property
    def url(self) -> str:
        return f"{self.protocol}://{self.host}:{self.port}"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ProxyInfo":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


def _headers() -> dict:
    return {"User-Agent": ua.random}


def _parse_ip_port_list(text: str, protocol: str, source: str) -> List[ProxyInfo]:
    proxies = []
    for line in text.strip().splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        parts = line.split(":")
        if len(parts) < 2:
            continue
        host = parts[0]
        try:
            port = int(parts[1].split()[0])
        except ValueError:
            continue
        proxies.append(ProxyInfo(host=host, port=port, protocol=protocol, source=source))
    return proxies


class BaseSource(ABC):
    name: str = "base"

    @abstractmethod
    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        ...


class FreeProxyListSource(BaseSource):
    name = "free-proxy-list"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        try:
            resp = await client.get("https://free-proxy-list.net/", headers=_headers(), timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            table = soup.find("table", class_="table")
            if not table:
                return proxies
            for row in table.find("tbody").find_all("tr"):
                cols = row.find_all("td")
                if len(cols) < 7:
                    continue
                proxies.append(ProxyInfo(
                    host=cols[0].text.strip(), port=int(cols[1].text.strip()),
                    protocol="https" if cols[6].text.strip().lower() == "yes" else "http",
                    country=cols[3].text.strip(), anonymity=cols[4].text.strip(), source=self.name,
                ))
        except Exception as e:
            logger.error("[%s] 爬取失败: %s", self.name, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class SSLProxiesSource(BaseSource):
    name = "sslproxies"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        try:
            resp = await client.get("https://www.sslproxies.org/", headers=_headers(), timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            table = soup.find("table", class_="table-striped") or soup.find("table", id="proxylisttable")
            if not table:
                return proxies
            for row in table.find("tbody").find_all("tr"):
                cols = row.find_all("td")
                if len(cols) < 4:
                    continue
                proxies.append(ProxyInfo(
                    host=cols[0].text.strip(), port=int(cols[1].text.strip()),
                    protocol="https",
                    country=cols[3].text.strip(), source=self.name,
                ))
        except Exception as e:
            logger.error("[%s] 爬取失败: %s", self.name, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class USProxySource(BaseSource):
    name = "us-proxy"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        try:
            resp = await client.get("https://www.us-proxy.org/", headers=_headers(), timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            table = soup.find("table", class_="table-striped") or soup.find("table", id="proxylisttable")
            if not table:
                return proxies
            for row in table.find("tbody").find_all("tr"):
                cols = row.find_all("td")
                if len(cols) < 4:
                    continue
                proxies.append(ProxyInfo(
                    host=cols[0].text.strip(), port=int(cols[1].text.strip()),
                    protocol="https" if cols[6].text.strip().lower() == "yes" else "http",
                    country=cols[3].text.strip(), source=self.name,
                ))
        except Exception as e:
            logger.error("[%s] 爬取失败: %s", self.name, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class SocksProxySource(BaseSource):
    name = "socks-proxy"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        try:
            resp = await client.get("https://www.socks-proxy.net/", headers=_headers(), timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            table = soup.find("table", class_="table-striped") or soup.find("table", id="proxylisttable")
            if not table:
                return proxies
            for row in table.find("tbody").find_all("tr"):
                cols = row.find_all("td")
                if len(cols) < 5:
                    continue
                version = cols[4].text.strip().lower()
                protocol = "socks5" if "5" in version else "socks4"
                proxies.append(ProxyInfo(
                    host=cols[0].text.strip(), port=int(cols[1].text.strip()),
                    protocol=protocol,
                    country=cols[3].text.strip(), source=self.name,
                ))
        except Exception as e:
            logger.error("[%s] 爬取失败: %s", self.name, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class ProxyScrapeSource(BaseSource):
    name = "proxyscrape"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        for protocol in ("http", "socks4", "socks5"):
            try:
                resp = await client.get(
                    "https://api.proxyscrape.com/v2/",
                    params={"request": "displayproxies", "protocol": protocol,
                            "timeout": 10000, "country": "all", "ssl": "all", "anonymity": "all"},
                    headers=_headers(), timeout=15,
                )
                resp.raise_for_status()
                proxies.extend(_parse_ip_port_list(resp.text, protocol if protocol != "http" else "http", self.name))
            except Exception as e:
                logger.error("[%s] 爬取失败 (%s): %s", self.name, protocol, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class GeonodeSource(BaseSource):
    name = "geonode"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        for page in range(1, 6):
            try:
                resp = await client.get(
                    "https://proxylist.geonode.com/api/proxy-list",
                    params={"limit": 100, "page": page, "sort_by": "lastChecked", "sort_type": "desc"},
                    headers=_headers(), timeout=15,
                )
                resp.raise_for_status()
                items = resp.json().get("data", [])
                if not items:
                    break
                for item in items:
                    host, port = item.get("ip", ""), item.get("port", "")
                    if not host or not port:
                        continue
                    protos = item.get("protocols", ["http"])
                    proxies.append(ProxyInfo(
                        host=host, port=int(port), protocol=protos[0] if protos else "http",
                        country=item.get("country", ""), anonymity=item.get("anonymityLevel", ""),
                        source=self.name,
                    ))
            except Exception as e:
                logger.error("[%s] 爬取失败 (page %d): %s", self.name, page, e)
                break
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class IP3366Source(BaseSource):
    name = "ip3366"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        for stype, protocol in [("1", "http"), ("2", "https")]:
            for page in range(1, 4):
                try:
                    resp = await client.get(
                        "http://www.ip3366.net/",
                        params={"stype": stype, "page": page},
                        headers=_headers(), timeout=15,
                    )
                    resp.raise_for_status()
                    resp.encoding = "gb2312"
                    soup = BeautifulSoup(resp.text, "lxml")
                    table = soup.find("table")
                    if not table:
                        continue
                    for row in table.find("tbody").find_all("tr"):
                        cols = row.find_all("td")
                        if len(cols) < 5:
                            continue
                        proxies.append(ProxyInfo(
                            host=cols[0].text.strip(), port=int(cols[1].text.strip()),
                            protocol=protocol, country=cols[4].text.strip(), source=self.name,
                        ))
                except Exception as e:
                    logger.error("[%s] 爬取失败 (page %d): %s", self.name, page, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class KuaidailiSource(BaseSource):
    name = "kuaidaili"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        for path in ("inha", "intr"):
            for page in range(1, 3):
                try:
                    resp = await client.get(
                        f"https://free.kuaidaili.com/free/{path}/{page}/",
                        headers=_headers(), timeout=15,
                    )
                    resp.raise_for_status()
                    soup = BeautifulSoup(resp.text, "lxml")
                    table = soup.find("table")
                    if not table:
                        continue
                    for row in table.find("tbody").find_all("tr"):
                        cols = row.find_all("td")
                        if len(cols) < 4:
                            continue
                        host = cols[0].text.strip()
                        port = cols[1].text.strip()
                        if not re.match(r"^\d+$", port):
                            continue
                        proxies.append(ProxyInfo(
                            host=host, port=int(port), protocol="http",
                            anonymity=cols[2].text.strip(), country=cols[3].text.strip(),
                            source=self.name,
                        ))
                except Exception as e:
                    logger.error("[%s] 爬取失败 (%s page %d): %s", self.name, path, page, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class Proxy89ipSource(BaseSource):
    name = "89ip"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        try:
            resp = await client.get(
                "https://www.89ip.cn/api",
                params={"num": 100, "nession": "true", "sep": "1"},
                headers=_headers(), timeout=15,
            )
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            table = soup.find("table")
            if not table:
                return proxies
            for row in table.find("tbody").find_all("tr"):
                cols = row.find_all("td")
                if len(cols) < 5:
                    continue
                port = cols[1].text.strip()
                if not re.match(r"^\d+$", port):
                    continue
                proxies.append(ProxyInfo(
                    host=cols[0].text.strip(), port=int(port), protocol="http",
                    country=cols[3].text.strip(), source=self.name,
                ))
        except Exception as e:
            logger.error("[%s] 爬取失败: %s", self.name, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class PubProxySource(BaseSource):
    name = "pubproxy"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        try:
            resp = await client.get(
                "http://pubproxy.com/api/proxy",
                params={"format": "json", "limit": 20, "type": "http"},
                headers=_headers(), timeout=15,
            )
            resp.raise_for_status()
            for item in resp.json().get("data", []):
                proxies.append(ProxyInfo(
                    host=item["ip"], port=int(item["port"]),
                    protocol=item.get("type", "http").lower(),
                    country=item.get("country", ""), source=self.name,
                ))
        except Exception as e:
            logger.error("[%s] 爬取失败: %s", self.name, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class OpenProxyListSource(BaseSource):
    name = "openproxylist"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        try:
            resp = await client.get("https://api.openproxylist.xyz/http.txt", headers=_headers(), timeout=15)
            resp.raise_for_status()
            proxies = _parse_ip_port_list(resp.text, "http", self.name)
        except Exception as e:
            logger.error("[%s] 爬取失败: %s", self.name, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class GitHubRawSource(BaseSource):
    name = "github-raw"

    GITHUB_URLS = [
        ("https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt", "http"),
        ("https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks4.txt", "socks4"),
        ("https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt", "socks5"),
        ("https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt", "http"),
        ("https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks4.txt", "socks4"),
        ("https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt", "socks5"),
        ("https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt", "http"),
        ("https://raw.githubusercontent.com/hookzof/socks5_list/master/proxy.txt", "socks5"),
        ("https://raw.githubusercontent.com/roosterkid/openproxylist/main/HTTPS_RAW.txt", "https"),
        ("https://raw.githubusercontent.com/mmpx12/proxy-list/master/http.txt", "http"),
        ("https://raw.githubusercontent.com/mmpx12/proxy-list/master/https.txt", "https"),
        ("https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks5.txt", "socks5"),
        ("https://raw.githubusercontent.com/prxchk/proxy-list/main/http.txt", "http"),
        ("https://raw.githubusercontent.com/sunny9577/proxy-scraper/master/generated/http_proxies.txt", "http"),
        ("https://raw.githubusercontent.com/dpangestuw/Free-Proxy/main/http_proxies.txt", "http"),
        ("https://raw.githubusercontent.com/rdavydov/proxy-list/main/proxies/http.txt", "http"),
        ("https://raw.githubusercontent.com/zevtyardt/proxy-list/main/http.txt", "http"),
        ("https://raw.githubusercontent.com/almroot/proxylist/master/list.txt", "http"),
        ("https://raw.githubusercontent.com/opsxcq/proxy-list/master/list.txt", "http"),
    ]

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        for url, protocol in self.GITHUB_URLS:
            try:
                resp = await client.get(url, headers=_headers(), timeout=20)
                resp.raise_for_status()
                proxies.extend(_parse_ip_port_list(resp.text, protocol, self.name))
            except Exception as e:
                logger.error("[%s] 爬取失败 (%s): %s", self.name, url, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class Fate0Source(BaseSource):
    name = "fate0"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        try:
            resp = await client.get(
                "https://raw.githubusercontent.com/fate0/proxylist/master/proxy.list",
                headers=_headers(), timeout=20,
            )
            resp.raise_for_status()
            for line in resp.text.strip().splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                host = item.get("host", "")
                port = item.get("port", 0)
                if not host or not port:
                    continue
                protocol = item.get("type", "http")
                country = item.get("country", "")
                proxies.append(ProxyInfo(
                    host=host, port=int(port), protocol=protocol,
                    country=country, source=self.name,
                ))
        except Exception as e:
            logger.error("[%s] 爬取失败: %s", self.name, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class SpysOneSource(BaseSource):
    name = "spysone"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        try:
            resp = await client.get("https://spys.me/proxy.txt", headers=_headers(), timeout=15)
            resp.raise_for_status()
            pattern = re.compile(r"(\d+\.\d+\.\d+\.\d+):(\d+)\s+([\w-]+)")
            for line in resp.text.splitlines():
                m = pattern.search(line)
                if m:
                    host, port, code = m.group(1), m.group(2), m.group(3)
                    protocol = "https" if "S" in code.split("-")[-1] else "http"
                    proxies.append(ProxyInfo(
                        host=host, port=int(port), protocol=protocol,
                        country=code[:2] if len(code) >= 2 else "", source=self.name,
                    ))
        except Exception as e:
            logger.error("[%s] 爬取失败: %s", self.name, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class FreeProxyWorldSource(BaseSource):
    name = "freeproxy-world"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        for page in range(1, 6):
            try:
                resp = await client.get(
                    "https://www.freeproxy.world/",
                    params={"type": "", "speed": "", "country": "", "port": "", "google": "", "page": page},
                    headers=_headers(), timeout=15,
                )
                resp.raise_for_status()
                soup = BeautifulSoup(resp.text, "lxml")
                table = soup.find("table")
                if not table:
                    break
                tbody = table.find("tbody")
                if not tbody:
                    break
                rows = tbody.find_all("tr")
                if not rows:
                    break
                for row in rows:
                    cols = row.find_all("td")
                    if len(cols) < 6:
                        continue
                    host = cols[0].text.strip()
                    port = cols[1].text.strip()
                    if not re.match(r"^\d+$", port):
                        continue
                    protocol = cols[5].text.strip().lower()
                    country = cols[2].text.strip()
                    proxies.append(ProxyInfo(
                        host=host, port=int(port), protocol=protocol,
                        country=country, source=self.name,
                    ))
            except Exception as e:
                logger.error("[%s] 爬取失败 (page %d): %s", self.name, page, e)
                break
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


class ProxyListPlusSource(BaseSource):
    name = "proxylistplus"

    async def fetch(self, client: httpx.AsyncClient) -> List[ProxyInfo]:
        proxies = []
        for page in range(1, 6):
            try:
                resp = await client.get(
                    f"https://list.proxylistplus.com/Fresh-HTTP-Proxy-List-{page}",
                    headers=_headers(), timeout=15,
                )
                resp.raise_for_status()
                soup = BeautifulSoup(resp.text, "lxml")
                table = soup.find("table", class_="bg")
                if not table:
                    continue
                rows = table.find_all("tr")[2:]
                for row in rows:
                    cols = row.find_all("td")
                    if len(cols) < 8:
                        continue
                    host = cols[1].text.strip()
                    port = cols[2].text.strip()
                    if not re.match(r"^\d+$", port):
                        continue
                    proxy_type = cols[3].text.strip().lower()
                    protocol = "https" if cols[6].text.strip().lower() == "yes" else "http"
                    country = cols[4].text.strip()
                    proxies.append(ProxyInfo(
                        host=host, port=int(port), protocol=protocol,
                        country=country, anonymity=proxy_type, source=self.name,
                    ))
            except Exception as e:
                logger.error("[%s] 爬取失败 (page %d): %s", self.name, page, e)
        logger.info("[%s] 获取到 %d 个代理", self.name, len(proxies))
        return proxies


ALL_SOURCES: List[BaseSource] = [
    FreeProxyListSource(),
    SSLProxiesSource(),
    USProxySource(),
    SocksProxySource(),
    ProxyScrapeSource(),
    GeonodeSource(),
    IP3366Source(),
    KuaidailiSource(),
    Proxy89ipSource(),
    PubProxySource(),
    OpenProxyListSource(),
    GitHubRawSource(),
    Fate0Source(),
    SpysOneSource(),
    FreeProxyWorldSource(),
    ProxyListPlusSource(),
]


async def fetch_all_proxies(sources: Optional[List[BaseSource]] = None) -> List[ProxyInfo]:
    if sources is None:
        sources = ALL_SOURCES
    all_proxies: List[ProxyInfo] = []
    async with httpx.AsyncClient(follow_redirects=True, verify=False) as client:
        tasks = [source.fetch(client) for source in sources]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for result in results:
            if isinstance(result, Exception):
                logger.error("源爬取出错: %s", result)
                continue
            all_proxies.extend(result)
    seen = set()
    unique = []
    for p in all_proxies:
        key = f"{p.host}:{p.port}"
        if key not in seen:
            seen.add(key)
            unique.append(p)
    logger.info("总共获取到 %d 个唯一代理", len(unique))
    return unique
