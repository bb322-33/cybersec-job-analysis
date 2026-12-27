"""可配置的定向网站采集适配器。

提供两种通用适配器 + 一个离线示例：
- JsonApiCollector：适配“分页 JSON 接口 + 点分字段路径”的招聘官网/公开 API；
- HtmlListCollector：适配“列表页 CSS 选择器 + 详情页正文选择器”的服务端渲染页面；
- collect_demo_fixture：解析 data/sample_sites/ 下的虚构示例站点，离线验证适配器。

合规：所有网络请求经 PoliteSession（robots + 限速 + 重试 + 缓存）。
注意：sources.yaml 中的真实 target 默认 enabled:false，使用前必须人工确认
目标站点 robots.txt 与用户协议允许采集，并按真实响应修改字段/选择器配置。
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..config import SAMPLE_SITES_DIR, sources_config
from ..utils.logging import get_logger
from .http_client import PoliteSession

logger = get_logger(__name__)


def get_by_path(obj: Any, dotted: str) -> Any:
    """按 a.b.0.c 点分路径取值；找不到返回 None。"""
    cur = obj
    for part in dotted.split("."):
        if cur is None:
            return None
        if part.isdigit():
            cur = cur[int(part)] if isinstance(cur, list) and int(part) < len(cur) else None
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def _as_raw_record(mapped: Dict[str, Any], source: str, url: str = "") -> Dict:
    # 稳定兜底 ID：内置 hash() 受 PYTHONHASHSEED 影响跨进程不一致，会破坏去重与复现
    fallback_raw = "|".join(str(mapped.get(k, "")) for k in ("title", "company", "city", "jd_text"))
    fallback_id = hashlib.sha1(fallback_raw.encode("utf-8")).hexdigest()[:12]
    return {
        "jd_id": str(mapped.get("jd_id") or f"{source}_{fallback_id}"),
        "source": source,
        "source_url": url,
        "collected_at": date.today().isoformat(),
        "title": (mapped.get("title") or "").strip(),
        "company": (mapped.get("company") or "").strip(),
        "city": (mapped.get("city") or "").strip(),
        "salary_text": (mapped.get("salary_text") or "").strip(),
        "experience": (mapped.get("experience") or "").strip(),
        "education": (mapped.get("education") or "").strip(),
        "role_family": "",
        "jd_text": mapped.get("jd_text") or "",
        "is_synthetic": False,
    }


class JsonApiCollector:
    def __init__(self, target_cfg: Dict, session: PoliteSession):
        self.cfg = target_cfg
        self.session = session
        self.fields = target_cfg.get("fields", {})

    def _map(self, item: Dict) -> Dict:
        return {std: get_by_path(item, path) for std, path in self.fields.items()}

    def collect(self) -> List[Dict]:
        out: List[Dict] = []
        tpl = self.cfg["url"]
        for page in range(self.cfg.get("page_start", 1),
                          self.cfg.get("max_pages", 1) + 1):
            url = tpl.format(page=page)
            logger.info("[JSON] 采集 %s", url)
            data = self.session.get(url).json()
            items = get_by_path(data, self.cfg.get("list_json_path", "")) or []
            for item in items:
                rec = _as_raw_record(self._map(item), f"site_{self.cfg['name']}", url)
                if rec["jd_text"] or rec["title"]:
                    out.append(rec)
        return out


class HtmlListCollector:
    def __init__(self, target_cfg: Dict, session: PoliteSession):
        self.cfg = target_cfg
        self.session = session

    @staticmethod
    def _field_text(node, spec: Dict) -> str:
        sel, attr = spec.get("selector"), spec.get("attr", "text")
        el = node.select_one(sel) if sel else node
        if el is None:
            return ""
        if attr == "text":
            return el.get_text(" ", strip=True)
        if attr == "html":
            return str(el)
        return el.get(attr, "") or ""

    def collect(self) -> List[Dict]:
        out: List[Dict] = []
        fields = self.cfg.get("fields", {})
        detail_spec = self.cfg.get("detail", {})
        for page in range(self.cfg.get("page_start", 1),
                          self.cfg.get("max_pages", 1) + 1):
            url = self.cfg["list_url"].format(page=page)
            logger.info("[HTML] 采集列表 %s", url)
            soup = BeautifulSoup(self.session.get(url).text, "lxml")
            for card in soup.select(self.cfg["item_selector"]):
                mapped = {k: self._field_text(card, spec) for k, spec in fields.items()}
                detail_url = mapped.pop("detail_url", "")
                if detail_url:
                    # 列表页中的 href 通常是相对路径，必须基于列表页 URL 转绝对地址
                    detail_url = urljoin(url, detail_url)
                if detail_url and detail_spec:
                    try:
                        dsoup = BeautifulSoup(self.session.get(detail_url).text, "lxml")
                        mapped["jd_text"] = self._field_text(dsoup, detail_spec["jd_text"])
                        if "salary_text" in detail_spec:
                            mapped["salary_text"] = self._field_text(dsoup, detail_spec["salary_text"])
                    except Exception as e:  # noqa: BLE001
                        logger.warning("详情页采集失败 %s: %s", detail_url, e)
                rec = _as_raw_record(mapped, f"site_{self.cfg['name']}", detail_url or url)
                if rec["jd_text"] or rec["title"]:
                    out.append(rec)
        return out


def collect_demo_fixture() -> List[Dict]:
    """解析离线示例站点（data/sample_sites/demo_jobs.json 与 demo_careers.html）。"""
    cfg = sources_config().get("demo_fixture", {})
    out: List[Dict] = []

    json_file = Path(cfg.get("json_file", SAMPLE_SITES_DIR / "demo_jobs.json"))
    if not json_file.is_absolute():
        json_file = Path(__file__).resolve().parents[3] / json_file
    if json_file.exists():
        data = json.loads(json_file.read_text(encoding="utf-8"))
        items = data["items"] if isinstance(data, dict) else data
        for item in items:
            mapped = {
                "jd_id": item.get("id"),
                "title": item.get("title"),
                "company": item.get("company"),
                "city": item.get("city"),
                "salary_text": item.get("salary"),
                "experience": item.get("experience"),
                "education": item.get("education"),
                "jd_text": item.get("description"),
            }
            out.append(_as_raw_record(mapped, "demo_fixture", str(json_file)))

    html_file = Path(cfg.get("html_file", SAMPLE_SITES_DIR / "demo_careers.html"))
    if not html_file.is_absolute():
        html_file = Path(__file__).resolve().parents[3] / html_file
    if html_file.exists():
        soup = BeautifulSoup(html_file.read_text(encoding="utf-8"), "lxml")
        for card in soup.select("div.job-card"):
            mapped = {
                "jd_id": card.get("data-job-id"),
                "title": (card.select_one("a.job-title").get_text(" ", strip=True)
                          if card.select_one("a.job-title") else ""),
                "company": (card.select_one(".company").get_text(" ", strip=True)
                            if card.select_one(".company") else ""),
                "city": (card.select_one(".city").get_text(" ", strip=True)
                         if card.select_one(".city") else ""),
                "salary_text": (card.select_one(".salary").get_text(" ", strip=True)
                                if card.select_one(".salary") else ""),
                "jd_text": (card.select_one("div.job-detail").get_text("\n", strip=True)
                            if card.select_one("div.job-detail") else ""),
            }
            out.append(_as_raw_record(mapped, "demo_fixture_html", str(html_file)))
    logger.info("离线示例站点解析得到 %d 条 JD", len(out))
    return out


def collect_enabled_targets(http_cfg: Optional[Dict] = None) -> List[Dict]:
    """采集 sources.yaml 中 enabled=true 的真实 target（默认没有启用项）。"""
    all_cfg = sources_config()
    http_cfg = http_cfg or all_cfg.get("http", {})
    session = PoliteSession(
        user_agent=http_cfg.get("user_agent", "cybersec-job-research/1.0"),
        min_interval_sec=http_cfg.get("min_interval_sec_per_host", 3.0),
        obey_robots=http_cfg.get("obey_robots", True),
        strict_robots_on_error=http_cfg.get("strict_robots_on_error", False),
        timeout_sec=http_cfg.get("timeout_sec", 15),
        max_retries=http_cfg.get("max_retries", 3),
        backoff_factor=http_cfg.get("backoff_factor", 2.0),
        use_cache=http_cfg.get("use_cache", True),
    )
    out: List[Dict] = []
    for target in all_cfg.get("targets", []):
        if not target.get("enabled"):
            continue
        if target["type"] == "json_api":
            out.extend(JsonApiCollector(target, session).collect())
        elif target["type"] == "html_list":
            out.extend(HtmlListCollector(target, session).collect())
        else:
            logger.warning("未知采集器类型: %s", target["type"])
    return out
