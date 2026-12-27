# -*- coding: utf-8 -*-
"""中国公共招聘网（人力资源和社会保障部主办，job.mohrss.gov.cn）合规采集器。

为什么单独写一个采集器（而不是用 generic_sites 的通用 HTML 适配器）：
该站列表页的职位数据不在静态 DOM 中，而是以 HTML 转义 JSON 放在
``<input id="findjoblist" value='[...]'>`` 里，需要解析该 JSON 才能拿到
岗位描述全文（字段 ``acb22a``）、薪资下限（``acb241``）、学历代码（``aac011``）等。

合规与最小化原则：
1. 该站 ``/robots.txt`` 实测为 HTTP 200 且 body 为空（无禁止规则）；仍通过
   :class:`~cyberjobs.collection.http_client.PoliteSession` 保持每主机 ≥3 秒间隔。
2. 只采集岗位公开信息（岗位名称、单位名称、岗位描述、薪资、学历要求、地区），
   不采集求职者/简历信息。
3. 列表 JSON 中的单位联系人（aae004）与联系电话（aae005）属于单位招聘联系方式，
   本采集器**故意不写入**数据集（数据最小化）；清洗器的 PII 脱敏作为第二道保险。
4. 仅采集课程研究所需规模（默认每个关键词最多 3 页、每页 20 条），不做全量抓取。
5. 数据仅用于课程研究，不得商用；转载/发布数据集前应再次核对网站声明与许可。

字段代码对照来自列表页自身的筛选项（2026 年侦察）：
- 学历 aac011：11 博士 / 14 硕士 / 21 本科 / 31 大专 / 41 中专 / 61 高中 / 90 其他
- 工作性质 acb239：1 全职 / 2 兼职 / 3 实习 / 4 临时 / 5 小时工 / 6 均可
  （注意：该站**没有**独立的“工作经验”结构化字段，经验要求写在岗位描述正文中，
  由清洗阶段的正则归一化抽取。）
- 薪资：页面渲染口径为 ``acb241 + "元以上"``，即月薪**下限**（人民币元/月），
  部分记录另有上限 acb242。
"""
from __future__ import annotations

import html as html_lib
import json
import re
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..config import RAW_DIR, sources_config
from ..utils.io import write_jsonl
from ..utils.logging import get_logger
from .http_client import PoliteSession

logger = get_logger(__name__)

DEFAULT_BASE_URL = "http://job.mohrss.gov.cn"
LIST_PATH = "/cjobs/jobinfolist/listJobinfolist"
DETAIL_PATH = "/cjobs/jobinfolist/cb21/showgw"

# 列表页筛选区 <div id="aac011"> 中的代码表
EDUCATION_CODE_MAP: Dict[str, str] = {
    "11": "博士",
    "14": "硕士",
    "21": "本科",
    "31": "大专",
    "41": "中专",
    "44": "职业高中",
    "47": "技工学校",
    "61": "高中",
    "71": "初中",
    "81": "小学",
    "90": "其他",
}

# 列表页筛选区 <div id="acb239"> 中的代码表（工作性质，不是工作经验）
JOB_NATURE_CODE_MAP: Dict[str, str] = {
    "1": "全职",
    "2": "兼职",
    "3": "实习",
    "4": "临时",
    "5": "小时工",
    "6": "均可",
}

# 网络工程 / 网络安全就业分析相关检索词（可在 sources.yaml 覆盖）
DEFAULT_KEYWORDS: List[str] = [
    "网络安全", "信息安全", "安全工程师", "渗透测试", "安全运维",
    "数据安全", "等保", "应急响应",
    "网络工程师", "网络运维", "网络管理", "网络技术",
    "系统运维", "运维工程师", "防火墙", "安全服务",
]

# 与探测脚本一致的表单默认参数（空值照抄页面表单，orderType=score）
_BASE_FORM: Dict[str, object] = {
    "pagecount": "", "totalpages": "", "totalcount": "",
    "ACB241": "", "rowid": "", "AAE397": "",
    "aab019_t": "", "aab019": "", "aab020_t": "", "aab020": "",
    "aab022_t": "", "aab022": "",
    "acb239_t": "", "acb239": "", "acb228_t": "", "acb228": "",
    "aac011_t": "", "aac011": "",
    "searchtype": "", "orderType": "score", "zcType": "",
    "AREA": "", "AREA_name": "", "ACA111": "", "ACA111_name": "",
    "s_aae397": "", "s_acb241": "0",
}

_WS_RE = re.compile(r"\s+")


def _clean_text(value: object) -> str:
    if value is None:
        return ""
    return _WS_RE.sub(" ", str(value)).strip()


def parse_findjoblist(page_html: str) -> List[Dict]:
    """从列表页 HTML 中解析 ``#findjoblist`` 内嵌的职位 JSON 数组。

    BeautifulSoup 读取属性时会自动做 HTML 实体反转义，个别页面版本使用单引号
    包裹属性且内部 ``&quot;`` 已被还原，因此再保留一次 ``html.unescape`` 兜底。
    """
    soup = BeautifulSoup(page_html, "lxml")
    tag = soup.select_one("#findjoblist")
    if tag is None:
        # 某些改版可能把 JSON 放在普通 <script> 变量 objlist 中
        m = re.search(r"var\s+objlist\s*=\s*eval\(\s*[\"'](#findjoblist)?", page_html)
        if not m:
            return []
        raise ValueError("未找到 #findjoblist 节点，且备用解析未实现")
    raw = tag.get("value", "") or ""
    raw = raw.strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = json.loads(html_lib.unescape(raw))
    if not isinstance(data, list):
        raise ValueError("#findjoblist 的值不是 JSON 数组")
    return [x for x in data if isinstance(x, dict)]


def parse_total_count(page_html: str) -> Optional[int]:
    """解析分页文案“当前第 1 页 /共 44条”中的总条数（解析失败返回 None）。"""
    m = re.search(r"共\s*([\d,]+)\s*条", page_html)
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _pick_city(obj: Dict) -> str:
    """地区字段口径：area_ 通常是省级名（如“江苏省”），aab302 是市/区。

    优先保留以“市”结尾的市级字段；否则退回省级，避免把“新吴区”这种区名
    当成城市统计。区县信息仍保留在 JD 正文/单位地址中。
    """
    area_prov = _clean_text(obj.get("area_"))
    area_local = _clean_text(obj.get("aab302"))
    if area_prov.endswith("市"):
        return area_prov
    if area_local.endswith("市"):
        return area_local
    return area_prov or area_local


def map_job_record(obj: Dict, base_url: str, fetched_at: str) -> Optional[Dict]:
    """把站点原始职位对象映射为项目标准 raw 记录；关键字段缺失返回 None。"""
    job_id = _clean_text(obj.get("acb200"))
    title = _clean_text(obj.get("aca112"))
    jd_text = _clean_text(obj.get("acb22a"))
    if not job_id or not title or len(jd_text) < 10:
        return None

    # acb241=月薪下限（元），acb242=月薪上限（元，可能为空/0）。
    # 页面可见文案只渲染“{acb241}元以上”，但 JSON 中的上限是站点结构化数据，
    # 优先保留区间；缺上限时忠实使用“元以上”下限口径。
    salary_low = obj.get("acb241")
    salary_high = obj.get("acb242")
    low_s = _clean_text(salary_low)
    high_s = _clean_text(salary_high)
    if low_s and high_s:
        try:
            if float(high_s) > 0 and float(high_s) >= float(low_s):
                salary_text = f"{low_s}-{high_s}元/月"
            else:
                salary_text = f"{low_s}元以上"
        except ValueError:
            salary_text = f"{low_s}元以上"
    elif low_s:
        salary_text = f"{low_s}元以上"
    else:
        salary_text = ""

    edu_code = _clean_text(obj.get("aac011"))
    nature_code = _clean_text(obj.get("acb239"))

    return {
        "jd_id": f"mohrss_{job_id}",
        "source": "site_mohrss",
        "source_url": urljoin(base_url, f"{DETAIL_PATH}?id={job_id}"),
        "title": title,
        "company": _clean_text(obj.get("aab004")),
        "city": _pick_city(obj),
        "salary_text": salary_text,
        "experience": "",  # 该站无结构化经验字段，经验要求在 acb22a 正文中
        "education": EDUCATION_CODE_MAP.get(edu_code, ""),
        "jd_text": jd_text,
        "collected_at": fetched_at,
        "is_synthetic": False,
        # 以下为来源附加字段（清洗主流程只取标准字段，附加信息保留在原始 JSONL）
        "job_nature": JOB_NATURE_CODE_MAP.get(nature_code, ""),
        "region_detail": _clean_text(obj.get("aab302")),
        "occupation": _clean_text(obj.get("aca111_")),
        "publish_date": _clean_text(obj.get("s_uptime")),
        "source_org": _clean_text(obj.get("org_")),
        # 明确不写入：aae004（单位联系人）、aae005（单位电话）、aae006 详细地址
    }


def collect_mohrss(*,
                   keywords: Optional[List[str]] = None,
                   max_pages_per_keyword: Optional[int] = None,
                   max_total_records: Optional[int] = None,
                   page_size: int = 20,
                   session: Optional[PoliteSession] = None,
                   output_path=RAW_DIR / "mohrss.jsonl",
                   save: bool = True) -> List[Dict]:
    """按关键词 + 分页检索并采集职位，按 acb200 跨关键词去重。

    Parameters
    ----------
    keywords:
        检索词列表，默认取 sources.yaml ``mohrss.keywords`` 或内置
        :data:`DEFAULT_KEYWORDS`。
    max_pages_per_keyword:
        每个关键词最多抓取页数（礼貌上限，默认配置 3 页）。
    page_size:
        站点每页条数（实测 20，仅用于日志展示）。
    save:
        是否把结果覆盖写入 ``data/raw/mohrss.jsonl``。
    """
    cfg = sources_config().get("mohrss", {}) or {}
    base_url = (cfg.get("base_url") or DEFAULT_BASE_URL).rstrip("/")
    list_url = base_url + LIST_PATH
    if keywords is None:
        keywords = cfg.get("keywords") or DEFAULT_KEYWORDS
    if max_pages_per_keyword is None:
        max_pages_per_keyword = int(cfg.get("max_pages_per_keyword", 3))
    if max_total_records is None:
        max_total_records = int(cfg.get("max_total_records", 900))
    page_size = int(cfg.get("page_size", page_size))

    http_cfg = sources_config().get("http", {}) or {}
    owns_session = session is None
    if session is None:
        session = PoliteSession(
            user_agent=http_cfg.get("user_agent", "cybersec-job-research/1.0"),
            min_interval_sec=float(http_cfg.get("min_interval_sec_per_host", 3.0)),
            obey_robots=bool(http_cfg.get("obey_robots", True)),
            strict_robots_on_error=bool(http_cfg.get("strict_robots_on_error", False)),
            timeout_sec=int(http_cfg.get("timeout_sec", 20)),
            max_retries=int(http_cfg.get("max_retries", 3)),
            backoff_factor=float(http_cfg.get("backoff_factor", 2.0)),
            use_cache=bool(http_cfg.get("use_cache", True)),
        )

    fetched_at = date.today().isoformat()
    records: Dict[str, Dict] = {}
    # 增量采集：若输出文件已存在，先载入既有记录，避免调整关键词后丢失早前采集
    if save and Path(output_path).exists():
        try:
            from ..utils.io import read_jsonl
            for old in read_jsonl(output_path):
                jid = old.get("jd_id")
                if jid:
                    records[jid] = old
            logger.info("[mohrss] 已载入既有缓存记录 %d 条（增量合并）", len(records))
        except Exception as e:  # noqa: BLE001
            logger.warning("[mohrss] 读取既有 %s 失败，将全新采集: %s", output_path, e)
    cap_reached = False
    try:
        for kw in keywords:
            if len(records) >= max_total_records:
                logger.info("[mohrss] 达到总记录上限 %d，停止后续关键词", max_total_records)
                cap_reached = True
                break
            kw_new = 0
            for page_no in range(1, max_pages_per_keyword + 1):
                if len(records) >= max_total_records:
                    cap_reached = True
                    break
                params = dict(_BASE_FORM)
                params.update({"pageNo": page_no, "textfield": kw})
                logger.info("[mohrss] 关键词=%r 第 %d/%d 页", kw, page_no, max_pages_per_keyword)
                # PoliteSession.get 只接收完整 URL；先用底层 requests 准备带 query 的 URL
                from requests import Request
                prepared = session.session.prepare_request(
                    Request("GET", list_url, params=params)
                )
                resp = session.get(prepared.url)
                page_html = resp.text

                objs = parse_findjoblist(page_html)
                if page_no == 1:
                    total = parse_total_count(page_html)
                    logger.info("[mohrss] 关键词=%r 站点报告总条数=%s，本页解析 %d 条",
                                kw, total, len(objs))
                if not objs:
                    logger.info("[mohrss] 关键词=%r 第 %d 页无数据，结束该关键词", kw, page_no)
                    break

                page_new = 0
                for obj in objs:
                    rec = map_job_record(obj, base_url, fetched_at)
                    if rec is None:
                        continue
                    if rec["jd_id"] not in records:
                        records[rec["jd_id"]] = rec
                        page_new += 1
                        kw_new += 1
                logger.info("[mohrss] 本页新增 %d 条（跨词去重后累计 %d）",
                            page_new, len(records))
                # 不足一页说明后面没有更多结果
                if len(objs) < page_size:
                    break
            logger.info("[mohrss] 关键词=%r 完成，新增 %d 条", kw, kw_new)
            if cap_reached:
                break
    finally:
        if owns_session:
            # PoliteSession 没有显式 close 也可，这里关闭底层连接池
            try:
                session.session.close()
            except Exception:  # noqa: BLE001
                pass

    rows = list(records.values())
    logger.info("[mohrss] 采集结束：%d 个关键词，去重后共 %d 条真实岗位",
                len(keywords), len(rows))
    if save and rows:
        write_jsonl(rows, output_path)
        logger.info("[mohrss] 已写入 %s", output_path)
    return rows
