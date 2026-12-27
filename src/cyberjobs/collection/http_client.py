"""合规 HTTP 采集会话。

合规设计（对应作业“遵守爬虫规范”要求）：
1. robots.txt：用 urllib.robotparser 按主机缓存规则；401/403 视为全站禁止；
   网络错误导致 robots 不可达时按 RFC 9309 视为“无规则”，但仍保持保守限速。
2. 限速：同一主机两次请求间隔不小于 min_interval_sec_per_host。
3. 礼貌标识：User-Agent 标明课程研究用途与联系方式（请把邮箱改成你自己的）。
4. 重试：指数退避，仅对 429/5xx 与网络异常重试；403/404 等不重试。
5. 缓存：成功 GET 的文本按 URL 哈希缓存到 data/interim/http_cache，便于复现与减少请求。

本模块只做“取页面”，不包含任何绕过验证码、登录或反爬机制的能力。
"""
from __future__ import annotations

import hashlib
import time
import urllib.robotparser
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import urlparse

import requests

from ..config import INTERIM_DIR
from ..utils.logging import get_logger

logger = get_logger(__name__)


class RobotsCache:
    def __init__(self, user_agent: str, obey: bool = True, strict_on_error: bool = False):
        self.user_agent = user_agent
        self.obey = obey
        self.strict_on_error = strict_on_error
        self._parsers: Dict[str, Optional[urllib.robotparser.RobotFileParser]] = {}

    def _origin(self, url: str) -> str:
        p = urlparse(url)
        return f"{p.scheme}://{p.netloc}"

    def can_fetch(self, url: str) -> bool:
        if not self.obey:
            return True
        origin = self._origin(url)
        if origin not in self._parsers:
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(origin + "/robots.txt")
            try:
                rp.read()
                self._parsers[origin] = rp
                logger.info("robots.txt 获取成功: %s", origin)
            except Exception as e:  # 网络错误 / 404 等
                logger.warning("robots.txt 不可达(%s): %s", origin, e)
                self._parsers[origin] = None
        rp = self._parsers[origin]
        if rp is None:
            # RFC 9309：robots 不可获取时通常视为无限制；strict 模式下保守禁止
            return not self.strict_on_error
        try:
            return rp.can_fetch(self.user_agent, url)
        except Exception:
            return False


class PoliteSession:
    def __init__(self,
                 user_agent: str = "cybersec-job-research/1.0 (+course-research)",
                 min_interval_sec: float = 3.0,
                 obey_robots: bool = True,
                 strict_robots_on_error: bool = False,
                 timeout_sec: int = 15,
                 max_retries: int = 3,
                 backoff_factor: float = 2.0,
                 use_cache: bool = True):
        self.min_interval = min_interval_sec
        self.timeout = timeout_sec
        self.max_retries = max_retries
        self.backoff = backoff_factor
        self.use_cache = use_cache
        self.robots = RobotsCache(user_agent, obey_robots, strict_robots_on_error)
        self._last_request_at: Dict[str, float] = {}
        self.cache_dir = INTERIM_DIR / "http_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": user_agent,
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        })

    def _cache_path(self, url: str) -> Path:
        h = hashlib.sha1(url.encode("utf-8")).hexdigest()[:20]
        return self.cache_dir / f"{h}.txt"

    def _wait_rate_limit(self, host: str) -> None:
        now = time.time()
        last = self._last_request_at.get(host, 0.0)
        wait = self.min_interval - (now - last)
        if wait > 0:
            logger.info("限速等待 %.1fs (%s)", wait, host)
            time.sleep(wait)
        self._last_request_at[host] = time.time()

    def get(self, url: str, *, force_refresh: bool = False) -> requests.Response:
        """发起合规 GET。命中缓存直接返回构造的 Response（status=200）。"""
        cache_file = self._cache_path(url)
        if self.use_cache and not force_refresh and cache_file.exists():
            text = cache_file.read_text(encoding="utf-8", errors="replace")
            resp = requests.Response()
            resp.status_code = 200
            resp._content = text.encode("utf-8")
            resp.url = url
            resp.encoding = "utf-8"  # 缓存文件统一以 UTF-8 写入
            resp.headers["X-From-Cache"] = "1"
            return resp

        if not self.robots.can_fetch(url):
            raise PermissionError(f"robots.txt 禁止抓取（或严格模式下不可达）: {url}")

        host = urlparse(url).netloc
        last_exc: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            self._wait_rate_limit(host)
            try:
                resp = self.session.get(url, timeout=self.timeout)
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"可重试状态码 {resp.status_code}")
                if resp.status_code in (401, 403):
                    raise PermissionError(f"目标拒绝访问 {resp.status_code}: {url}")
                resp.raise_for_status()
                # 不少政府/老站点响应头不带 charset，requests 会误判为 ISO-8859-1
                if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
                    resp.encoding = resp.apparent_encoding or "utf-8"
                if self.use_cache and resp.ok:
                    cache_file.write_text(resp.text, encoding="utf-8")
                return resp
            except PermissionError:
                raise
            except Exception as e:  # noqa: BLE001 - 需要统一重试
                last_exc = e
                if attempt < self.max_retries:
                    sleep_s = self.backoff ** (attempt - 1)
                    logger.warning("第 %d 次请求失败(%s)，%.1fs 后重试: %s",
                                   attempt, e, sleep_s, url)
                    time.sleep(sleep_s)
        raise RuntimeError(f"请求 {url} 连续失败: {last_exc}")
