"""公开招聘数据集导入器。

把自行下载并放置到 data/external/ 的公开数据集（CSV/Excel）转换为统一 raw JSONL。
- 列名优先使用 config/sources.yaml 中显式 column_map；
- 未配置时按候选列名自动识别（不同数据集表头差异较大，导入后请抽查）；
- 本模块不代替下载、不绕过数据集许可，仅做本地格式转换。

已调研的可引用来源（详见 reports/report.md 数据章节与 references.bib）：
- ModelScope 数据集 mungeryang/boss_zhipin
  https://www.modelscope.cn/datasets/mungeryang/boss_zhipin/
- 阿里云天池数据集 221302《岗位数据》
  https://tianchi.aliyun.com/dataset/221302
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from ..config import ROOT, sources_config
from ..utils.logging import get_logger

logger = get_logger(__name__)

CANDIDATE_COLUMNS: Dict[str, List[str]] = {
    "jd_id": ["jd_id", "job_id", "id", "职位id"],
    "title": ["title", "job_title", "position", "岗位名称", "职位名称", "招聘岗位"],
    "company": ["company", "company_name", "公司名称", "招聘公司"],
    "city": ["city", "work_city", "工作城市", "城市", "工作地点"],
    "salary_text": ["salary", "salary_text", "薪资", "工资", "薪酬"],
    "experience": ["experience", "work_year", "工作经验", "经验要求"],
    "education": ["education", "degree", "学历要求", "学历"],
    "jd_text": ["jd_text", "job_description", "description", "job_detail",
                "岗位描述", "职位描述", "岗位职责", "jd", "content", "detail"],
}


def _resolve_column(df_columns: List[str], std_field: str, explicit: Optional[str]) -> Optional[str]:
    cols = list(df_columns)
    if explicit and explicit in cols:
        return explicit
    lower_map = {c.lower(): c for c in cols}
    for cand in CANDIDATE_COLUMNS.get(std_field, []):
        if cand in cols:
            return cand
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    return None


def import_one_dataset(ds_cfg: Dict) -> List[Dict]:
    rel_file = ds_cfg["file"]
    path = Path(rel_file)
    if not path.is_absolute():
        path = ROOT / rel_file
    if not path.exists():
        logger.warning("数据集文件不存在，跳过 %s：%s（请按 sources.yaml 说明下载）",
                       ds_cfg["name"], path)
        return []

    if path.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(path)
    else:
        df = pd.read_csv(path)
    logger.info("导入数据集 %s：%d 行，列=%s", ds_cfg["name"], len(df), list(df.columns)[:15])

    explicit_map = ds_cfg.get("column_map", {}) or {}
    resolved = {std: _resolve_column(df.columns, std, explicit_map.get(std))
                for std in CANDIDATE_COLUMNS}

    if not resolved["jd_text"] and not resolved["title"]:
        raise ValueError(f"{ds_cfg['name']} 无法识别标题/正文字段，请在 column_map 显式配置：{list(df.columns)}")

    out: List[Dict] = []
    for i, row in df.iterrows():
        def val(k):
            col = resolved.get(k)
            if not col:
                return ""
            v = row.get(col, "")
            return "" if pd.isna(v) else str(v).strip()

        jd_text = val("jd_text")
        title = val("title")
        if not jd_text and not title:
            continue
        out.append({
            "jd_id": val("jd_id") or f"{ds_cfg['name']}_{i:06d}",
            "source": f"ext_{ds_cfg['name']}",
            "source_url": ds_cfg.get("source_url", ""),
            "collected_at": date.today().isoformat(),
            "title": title,
            "company": val("company"),
            "city": val("city"),
            "salary_text": val("salary_text"),
            "experience": val("experience"),
            "education": val("education"),
            "role_family": "",
            "jd_text": jd_text or title,
            "is_synthetic": False,
        })
    logger.info("数据集 %s 转换得到 %d 条记录", ds_cfg["name"], len(out))
    return out


def import_all_enabled() -> List[Dict]:
    out: List[Dict] = []
    for ds_cfg in sources_config().get("external_datasets", []):
        if not ds_cfg.get("enabled"):
            continue
        out.extend(import_one_dataset(ds_cfg))
    return out
