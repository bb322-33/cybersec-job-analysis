"""JD 清洗流水线：HTML 去除、规范化、PII 脱敏、薪资/经验/学历结构化、去重。

用法：
    from cyberjobs.cleaning.clean import run_cleaning
    report = run_cleaning()
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from bs4 import BeautifulSoup

from ..collection.relevance import decide_relevance
from ..config import (JD_FIELDS, PROCESSED_DIR, RAW_DIR, sources_config,
                      taxonomy_config)
from ..utils.io import read_jsonl, write_csv
from ..utils.logging import get_logger

logger = get_logger(__name__)

# ------------------------------------------------------------------
# 1. 文本规范化
# ------------------------------------------------------------------

def strip_html(text: str) -> str:
    if not text:
        return ""
    if "<" in text and ">" in text:
        text = BeautifulSoup(text, "lxml").get_text("\n")
    text = html.unescape(text)
    return text


def normalize_text(text: str) -> str:
    text = strip_html(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u3000", " ")
    lines = []
    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ------------------------------------------------------------------
# 2. 脱敏（仅处理公开 JD 中出现的联系方式/证件号；不做姓名推断）
# ------------------------------------------------------------------

REDACTION_PATTERNS: List[Tuple[str, re.Pattern, str]] = [
    ("id_card", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"), "[IDCARD]"),
    ("phone", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "[PHONE]"),
    ("landline", re.compile(r"(?<!\d)0\d{2,3}-?\d{7,8}(?!\d)"), "[TEL]"),
    ("email", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), "[EMAIL]"),
    ("qq", re.compile(r"((?:QQ|qq|企鹅)(?:群号|群|号)?[:：\s]*)(\d{5,11})"), r"\1[QQ]"),
    ("wechat", re.compile(r"((?:微信|wechat|WeChat|VX|vx|WX|wx)(?:号)?[:：\s]*)"
                          r"([A-Za-z][A-Za-z0-9_\-]{5,19}|\d{5,11})"), r"\1[WECHAT]"),
]


def redact_pii(text: str) -> Tuple[str, Dict[str, int]]:
    counts: Dict[str, int] = {}
    for name, pattern, repl in REDACTION_PATTERNS:
        text, n = pattern.subn(repl, text)
        if n:
            counts[name] = counts.get(name, 0) + n
    return text, counts


# ------------------------------------------------------------------
# 3. 薪资 / 经验 / 学历结构化
# ------------------------------------------------------------------

def parse_salary(salary_text: str) -> Tuple[Optional[float], Optional[float]]:
    """统一换算为“千元/月”(K)。支持 K、千-万、万-万、万元/年。"""
    if not salary_text:
        return None, None
    s = salary_text.replace(" ", "").replace("～", "-").replace("~", "-").replace("—", "-")

    m = re.search(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\s*万?元?/年", s)
    if m:
        return round(float(m.group(1)) * 10 / 12, 1), round(float(m.group(2)) * 10 / 12, 1)

    m = re.search(r"(\d+(?:\.\d+)?)\s*千-(\d+(?:\.\d+)?)\s*万", s)
    if m:
        return float(m.group(1)), round(float(m.group(2)) * 10, 1)

    m = re.search(r"(\d+(?:\.\d+)?)\s*万-(\d+(?:\.\d+)?)\s*万", s)
    if m:
        return round(float(m.group(1)) * 10, 1), round(float(m.group(2)) * 10, 1)

    m = re.search(r"(\d+(?:\.\d+)?)\s*千-(\d+(?:\.\d+)?)\s*千", s)
    if m:
        return float(m.group(1)), float(m.group(2))

    m = re.search(r"(\d+(?:\.\d+)?)\s*[kK]?-(\d+(?:\.\d+)?)\s*[kK]", s)
    if m:
        return float(m.group(1)), float(m.group(2))

    m = re.search(r"(\d+(?:\.\d+)?)\s*[kK]", s)
    if m:
        v = float(m.group(1))
        return v, v

    # —— 人民币“元”为单位的口径（政府/公共招聘网站常见） ——
    # 年薪：80000-120000元/年 或 100000元/年，换算为千元/月
    m = re.search(r"(\d{5,7})\s*-\s*(\d{5,7})\s*元?\s*/\s*年", s)
    if m:
        return round(float(m.group(1)) / 12000, 1), round(float(m.group(2)) / 12000, 1)
    m = re.search(r"(\d{5,7})\s*元\s*/\s*年", s)
    if m:
        v = round(float(m.group(1)) / 12000, 1)
        return v, v
    # 月薪区间：5000-7000元/月、5000-7000元、4000-6500
    m = re.search(r"(\d{4,6})\s*-\s*(\d{4,6})\s*元?\s*/?\s*月", s)
    if m:
        return round(float(m.group(1)) / 1000, 1), round(float(m.group(2)) / 1000, 1)
    m = re.search(r"(\d{4,6})\s*-\s*(\d{4,6})\s*元", s)
    if m:
        return round(float(m.group(1)) / 1000, 1), round(float(m.group(2)) / 1000, 1)
    # 月薪下限：5000元以上（高值未知，返回 (下限, None)）
    m = re.search(r"(\d{4,6})\s*元以上", s)
    if m:
        return round(float(m.group(1)) / 1000, 1), None
    # 单值月薪：5000元/月
    m = re.search(r"(\d{4,6})\s*元\s*/\s*月", s)
    if m:
        v = round(float(m.group(1)) / 1000, 1)
        return v, v
    return None, None


def normalize_experience(text: str) -> str:
    if not text:
        return "未知"
    t = str(text)
    if re.search(r"应届|在校|实习|无经验", t):
        return "应届/实习"
    if re.search(r"10\s*年以上|十年以上", t):
        return "10年以上"
    if re.search(r"5\s*-\s*10\s*年|5~10年", t):
        return "5-10年"
    if re.search(r"3\s*-\s*5\s*年|3~5年", t):
        return "3-5年"
    if re.search(r"1\s*-\s*3\s*年|1~3年", t):
        return "1-3年"
    if re.search(r"1\s*年以内|一年以内", t):
        return "1年以内"
    # 优先匹配明确的经验语境（“3年以上相关工作经验”），避免把“公司成立于2015年”
    # 这类 4 位年份误判为经验年限
    m = re.search(r"(\d{1,2})\s*年(?:以上|及以上)?[^\n。；;]{0,12}?"
                  r"(?:相关)?(?:工作|从业|行业|项目)?经验", t)
    if not m:
        m = re.search(r"(?:工作经验|从业经验|相关经验|经验要求|任职资格|岗位要求)"
                      r"[^\n。；;]{0,24}?(\d{1,2})\s*年", t)
    if not m:
        # 兜底：1-2 位数字的“X年/X年以上”（(?<!\d) 排除 2015 等 4 位年份片段）
        m = re.search(r"(?<!\d)(\d{1,2})\s*年(?:以上|及以上)?", t)
    if m:
        y = int(m.group(1))
        if y < 1:
            return "1年以内"
        if y <= 3:
            return "1-3年"
        if y <= 5:
            return "3-5年"
        if y <= 10:
            return "5-10年"
        return "10年以上"
    return "未知"


def normalize_education(text: str) -> str:
    if not text:
        return "未知"
    t = str(text)
    if "博士" in t:
        return "博士"
    if "硕士" in t or "研究生" in t:
        return "硕士"
    if "本科" in t or "学士" in t or "统招一本" in t:
        return "本科"
    if "大专" in t or "专科" in t or "高职" in t:
        return "大专"
    if "中专" in t or "高中" in t:
        return "中专/高中"
    if "不限" in t:
        return "学历不限"
    return "未知"


# ------------------------------------------------------------------
# 4. 岗位族归类（真实数据无 role_family 时按标题+正文关键词）
# ------------------------------------------------------------------

_ROLE_RULES = taxonomy_config().get("role_families", [])
ROLE_CODE_TO_NAME = {r["code"]: r["name"] for r in _ROLE_RULES}


def classify_role(title: str, text: str = "") -> str:
    """按关键词加权评分归类岗位族。

    - 标题命中权重 5（标题是岗位身份最强信号，避免正文里顺带提到“网络/安全”
      就把销售、EHS 等岗位误分类）；
    - 正文（前 1200 字）每次命中权重 1，单个关键词最多计 3 次，防止长 JD 刷屏；
    - 总分相同按 skills_taxonomy.yaml 中岗位族配置顺序（安全细分族优先于泛 IT 族）。
    """
    t = (title or "").lower()
    body = (text[:1200] if text else "").lower()
    best_code, best_score = "other", 0
    best_title_score = 0
    for rule in _ROLE_RULES:
        title_score, body_score = 0, 0
        for kw in rule["keywords"]:
            k = kw.lower()
            if k in t:
                title_score += 5 * min(3, t.count(k))
            if k in body:
                body_score += min(3, body.count(k))
        score = title_score + body_score
        if score > best_score:
            best_code, best_score = rule["code"], score
            best_title_score = title_score
    # 标题没有任何岗位族信号时，仅凭正文顺带提到的词容易误分类
    # （如“IT主管”JD 中提到“审计/安全”字样）；要求至少 3 个正文命中证据
    if best_title_score == 0 and best_score < 3:
        return "other"
    return best_code


# ------------------------------------------------------------------
# 5. 主流程
# ------------------------------------------------------------------

def _near_duplicate(a: str, b: str) -> bool:
    head_a, head_b = a[:160], b[:160]
    return SequenceMatcher(None, head_a, head_b).ratio() > 0.92


def run_cleaning(raw_dir: Path | str = RAW_DIR,
                 out_dir: Path | str = PROCESSED_DIR) -> Dict:
    raw_dir = Path(raw_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_files = sorted(raw_dir.glob("*.jsonl"))
    records: List[Dict] = []
    for fp in raw_files:
        records.extend(read_jsonl(fp))
    logger.info("读取原始记录 %d 条（%d 个文件）", len(records), len(raw_files))

    rows: List[Dict] = []
    gold_skills_rows: List[Dict] = []
    gold_fields_rows: List[Dict] = []
    stats = {"raw_count": len(records), "by_source": {}, "redaction": {},
             "exact_duplicates": 0, "near_duplicates": 0,
             "salary_parsed": 0, "missing_text": 0, "missing_title": 0,
             "mohrss_total": 0, "mohrss_relevant": 0,
             "mohrss_filtered": 0, "mohrss_filter_reasons": {}}
    relevance_audit: List[Dict] = []
    min_jd_chars = int((sources_config().get("mohrss", {}) or {})
                       .get("relevance_min_jd_chars", 30))

    seen_hashes: Dict[str, str] = {}
    accepted_texts: List[Tuple[str, str, str]] = []  # (hash, title, head)

    for rec in records:
        raw_text = rec.get("jd_text", "") or ""
        clean = normalize_text(raw_text)
        clean, red_counts = redact_pii(clean)
        for k, v in red_counts.items():
            stats["redaction"][k] = stats["redaction"].get(k, 0) + v

        if not clean:
            stats["missing_text"] += 1
            continue
        title = (rec.get("title") or "").strip()
        if not title:
            stats["missing_title"] += 1
            title = clean.split("\n")[0][:40]

        # 真实政府招聘网站全文检索噪声大：对 site_mohrss 做可审计的岗位相关性筛选
        if rec.get("source") == "site_mohrss":
            stats["mohrss_total"] += 1
            relevant, tier, reasons, it_hits, ehs_hits = decide_relevance(
                title, clean, min_jd_chars=min_jd_chars)
            relevance_audit.append({
                "jd_id": rec.get("jd_id", ""),
                "title": title,
                "company": rec.get("company", ""),
                "city": rec.get("city", ""),
                "relevant": int(relevant),
                "tier": tier,
                "reasons": " | ".join(reasons),
                "it_hits": it_hits,
                "ehs_hits": ehs_hits,
                "jd_chars": len(re.sub(r"\s", "", clean)),
                "source_url": rec.get("source_url", ""),
            })
            if not relevant:
                stats["mohrss_filtered"] += 1
                stats["mohrss_filter_reasons"][tier] = \
                    stats["mohrss_filter_reasons"].get(tier, 0) + 1
                continue
            stats["mohrss_relevant"] += 1

        text_hash = hashlib.sha1(clean.encode("utf-8")).hexdigest()[:16]
        if text_hash in seen_hashes:
            stats["exact_duplicates"] += 1
            continue

        city = rec.get("city") or ""
        is_dup_near = False
        for h, t, head in accepted_texts:
            if t == title and _near_duplicate(clean, head):
                is_dup_near = True
                break
        if is_dup_near:
            stats["near_duplicates"] += 1
            continue

        seen_hashes[text_hash] = rec.get("jd_id", "")
        accepted_texts.append((text_hash, title, clean))

        sal_lo, sal_hi = parse_salary(rec.get("salary_text", ""))
        if sal_lo is not None:
            stats["salary_parsed"] += 1

        role_code = rec.get("role_family") or classify_role(title, clean)
        role_name = rec.get("role_family_name") or ROLE_CODE_TO_NAME.get(role_code, "其他/未分类")

        row = {
            "jd_id": rec.get("jd_id", ""),
            "source": rec.get("source", ""),
            "source_url": rec.get("source_url", ""),
            "collected_at": rec.get("collected_at", ""),
            "title": title,
            "company": rec.get("company", ""),
            "city": city,
            "salary_text": rec.get("salary_text", ""),
            "salary_min_k": sal_lo if sal_lo is not None else "",
            "salary_max_k": sal_hi if sal_hi is not None else "",
            # 人社部等站点无结构化经验字段，需要扫描完整正文识别“X年工作经验”
            "experience": normalize_experience(rec.get("experience", "") or clean),
            "education": normalize_education(rec.get("education", "") or clean),
            "role_family": role_code,
            "jd_text": clean,
            "text_hash": text_hash,
            "redaction_count": sum(red_counts.values()),
            "is_synthetic": bool(rec.get("is_synthetic", False)),
        }
        rows.append(row)
        stats["by_source"][row["source"]] = stats["by_source"].get(row["source"], 0) + 1

        # 合成数据自带金标：单独落盘，供评估使用（真实数据由人工标注产生）
        detail = rec.get("gold_skill_detail")
        if detail:
            for d in detail:
                gold_skills_rows.append({
                    "jd_id": row["jd_id"], "skill_name": d["skill_name"],
                    "annotator": "synthetic_generator",
                    "provenance": d.get("provenance", ""),
                    "evidence_bullet": d.get("evidence_bullet", ""),
                })
        else:
            for sk in rec.get("gold_skills", []) or []:
                gold_skills_rows.append({"jd_id": row["jd_id"], "skill_name": sk,
                                         "annotator": "synthetic_generator",
                                         "provenance": "", "evidence_bullet": ""})
        gf = rec.get("gold_fields")
        if gf:
            gold_fields_rows.append({"jd_id": row["jd_id"], **gf})

    out_csv = out_dir / "jds_clean.csv"
    write_csv(rows, out_csv, JD_FIELDS)
    if gold_skills_rows:
        write_csv(gold_skills_rows, out_dir / "synthetic_gold_skills.csv",
                  ["jd_id", "skill_name", "annotator", "provenance", "evidence_bullet"])
    if gold_fields_rows:
        write_csv(gold_fields_rows, out_dir / "synthetic_gold_fields.csv")
    if relevance_audit:
        write_csv(relevance_audit, out_dir / "mohrss_relevance_audit.csv",
                  ["jd_id", "title", "company", "city", "relevant", "tier",
                   "reasons", "it_hits", "ehs_hits", "jd_chars", "source_url"])

    stats["clean_count"] = len(rows)
    stats["gold_skill_rows"] = len(gold_skills_rows)
    with (out_dir / "cleaning_report.json").open("w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    logger.info("清洗完成：输入 %d -> 输出 %d（精确去重 %d，近似去重 %d）",
                stats["raw_count"], stats["clean_count"],
                stats["exact_duplicates"], stats["near_duplicates"])
    logger.info("脱敏命中：%s", stats["redaction"])
    return stats
