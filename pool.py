import json
import time
import logging
import random
from typing import List, Optional
from pathlib import Path

from config import PROXY_FILE
from sources import ProxyInfo

logger = logging.getLogger(__name__)


class ProxyPool:
    def __init__(self, proxy_file: str = PROXY_FILE):
        self.proxy_file = proxy_file
        self._proxies: dict[str, ProxyInfo] = {}
        self._load()

    def _load(self):
        path = Path(self.proxy_file)
        if not path.exists():
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for item in data:
                proxy = ProxyInfo.from_dict(item)
                key = f"{proxy.host}:{proxy.port}"
                self._proxies[key] = proxy
            logger.info("从文件加载了 %d 个代理", len(self._proxies))
        except Exception as e:
            logger.error("加载代理文件失败: %s", e)

    def _save(self):
        data = [p.to_dict() for p in self._proxies.values()]
        path = Path(self.proxy_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        logger.debug("保存了 %d 个代理到文件", len(data))

    def add(self, proxies: List[ProxyInfo], save: bool = True):
        added = 0
        for proxy in proxies:
            key = f"{proxy.host}:{proxy.port}"
            if key in self._proxies:
                existing = self._proxies[key]
                existing.speed = proxy.speed
                existing.last_verified = proxy.last_verified
                existing.success_count += proxy.success_count
                existing.fail_count += proxy.fail_count
            else:
                self._proxies[key] = proxy
                added += 1
        if save:
            self._save()
        logger.info("新增 %d 个代理，池中总数 %d", added, len(self._proxies))

    def remove(self, host: str, port: int) -> bool:
        key = f"{host}:{port}"
        if key in self._proxies:
            del self._proxies[key]
            self._save()
            return True
        return False

    def remove_dead(self, max_fail: int = 5):
        before = len(self._proxies)
        self._proxies = {
            k: v for k, v in self._proxies.items()
            if v.fail_count < max_fail
        }
        removed = before - len(self._proxies)
        if removed > 0:
            self._save()
            logger.info("移除 %d 个失效代理", removed)

    def get_all(self) -> List[ProxyInfo]:
        return list(self._proxies.values())

    def get_valid(self, max_age: float = 3600) -> List[ProxyInfo]:
        now = time.time()
        return [
            p for p in self._proxies.values()
            if p.last_verified > 0 and (now - p.last_verified) < max_age
        ]

    def get_random(self, protocol: Optional[str] = None) -> Optional[ProxyInfo]:
        pool = self.get_valid()
        if protocol:
            pool = [p for p in pool if p.protocol == protocol]
        if not pool:
            return None
        return random.choice(pool)

    def get_best(self, n: int = 10, protocol: Optional[str] = None) -> List[ProxyInfo]:
        pool = self.get_valid()
        if protocol:
            pool = [p for p in pool if p.protocol == protocol]
        pool.sort(key=lambda p: (p.speed, -p.fail_count))
        return pool[:n]

    def clear(self):
        self._proxies.clear()
        self._save()
        logger.info("代理池已清空")

    def stats(self) -> dict:
        valid = self.get_valid()
        return {
            "total": len(self._proxies),
            "valid": len(valid),
            "sources": list(set(p.source for p in self._proxies.values())),
            "avg_speed": round(
                sum(p.speed for p in valid) / len(valid), 3
            ) if valid else 0,
        }

    def __len__(self):
        return len(self._proxies)
