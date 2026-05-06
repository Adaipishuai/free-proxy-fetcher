import re
import json
import time
import asyncio
import logging
from typing import List, Tuple, Optional

import httpx
from fake_useragent import UserAgent

from config import TEST_URL, TEST_URLS, TEST_TIMEOUT, MAX_CONCURRENT, VERIFY_IP
from sources import ProxyInfo

logger = logging.getLogger(__name__)
ua = UserAgent()

_IP_RE = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")


def _extract_ip(text: str) -> Optional[str]:
    text = text.strip()
    try:
        data = json.loads(text)
        for key in ("ip", "origin", "clientIp", "YourFuckingIPAddress"):
            if key in data:
                return str(data[key]).strip()
    except (json.JSONDecodeError, ValueError):
        pass
    m = _IP_RE.search(text)
    if m:
        return m.group(1)
    return None


async def get_local_ip(timeout: int = 10) -> Optional[str]:
    try:
        async with httpx.AsyncClient(verify=False, follow_redirects=True) as client:
            for url in TEST_URLS[:4]:
                try:
                    resp = await client.get(url, timeout=timeout, headers={"User-Agent": ua.random})
                    if resp.status_code == 200:
                        ip = _extract_ip(resp.text)
                        if ip:
                            logger.info("本机 IP: %s (via %s)", ip, url)
                            return ip
                except Exception:
                    continue
    except Exception as e:
        logger.warning("获取本机 IP 失败: %s", e)
    return None


async def test_single_proxy(
    proxy: ProxyInfo,
    test_urls: List[str] = None,
    timeout: int = TEST_TIMEOUT,
    local_ip: Optional[str] = None,
    verify_ip: bool = VERIFY_IP,
) -> Tuple[ProxyInfo, bool, float, str]:
    if test_urls is None:
        test_urls = TEST_URLS
    proxy_url = proxy.url
    elapsed = 0.0
    detected_ip = ""

    for url in test_urls:
        start = time.monotonic()
        try:
            async with httpx.AsyncClient(
                proxy=proxy_url, verify=False, follow_redirects=True,
            ) as client:
                resp = await client.get(
                    url,
                    timeout=timeout,
                    headers={"User-Agent": ua.random},
                )
                elapsed = time.monotonic() - start
                if resp.status_code == 200:
                    detected_ip = _extract_ip(resp.text)
                    if verify_ip and local_ip and detected_ip:
                        if detected_ip == local_ip:
                            logger.debug("代理 %s 未改变 IP (仍为 %s)，判定无效", proxy.url, local_ip)
                            continue
                    return proxy, True, elapsed, detected_ip
        except Exception:
            elapsed = time.monotonic() - start
            continue
    return proxy, False, elapsed, detected_ip


async def validate_proxies(
    proxies: List[ProxyInfo],
    test_urls: List[str] = None,
    timeout: int = TEST_TIMEOUT,
    concurrency: int = MAX_CONCURRENT,
) -> List[ProxyInfo]:
    if not proxies:
        return []
    if test_urls is None:
        test_urls = TEST_URLS

    local_ip = None
    if VERIFY_IP:
        local_ip = await get_local_ip()
        if not local_ip:
            logger.warning("无法获取本机 IP，将跳过 IP 真实性校验")

    semaphore = asyncio.Semaphore(concurrency)
    valid_proxies: List[ProxyInfo] = []
    now = time.time()

    async def _check(proxy: ProxyInfo) -> Tuple[ProxyInfo, bool, float, str]:
        async with semaphore:
            return await test_single_proxy(proxy, test_urls, timeout, local_ip)

    tasks = [_check(p) for p in proxies]
    total = len(tasks)
    done_count = 0
    for coro in asyncio.as_completed(tasks):
        proxy, ok, elapsed, detected_ip = await coro
        done_count += 1
        if ok:
            proxy.speed = round(elapsed, 3)
            proxy.last_verified = now
            proxy.success_count += 1
            proxy.proxy_ip = detected_ip
            valid_proxies.append(proxy)
            logger.debug("✓ %s  %.2fs  IP=%s", proxy.url, elapsed, detected_ip)
        else:
            proxy.fail_count += 1
            logger.debug("✗ %s", proxy.url)
        if done_count % 100 == 0:
            logger.info("验证进度: %d/%d, 有效: %d", done_count, total, len(valid_proxies))

    valid_proxies.sort(key=lambda p: p.speed)
    logger.info("验证完成: %d/%d 个代理可用", len(valid_proxies), total)
    return valid_proxies
