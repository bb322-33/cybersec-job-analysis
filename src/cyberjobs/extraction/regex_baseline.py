"""正则 + 技能词典 baseline 抽取器。

这是作业要求的对照 baseline：不使用任何模型，仅靠人工词典与正则。
输出 data/processed/extraction_regex.csv（长表，一条命中一行）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd

from ..config import EXTRACTION_FIELDS, PROCESSED_DIR
from ..utils.io import write_csv
from ..utils.logging import get_logger
from .skills_dict import SkillTaxonomy

logger = get_logger(__name__)


def run_regex_extraction(jds_csv: Path | str = PROCESSED_DIR / "jds_clean.csv",
                         out_csv: Path | str = PROCESSED_DIR / "extraction_regex.csv",
                         taxonomy: Optional[SkillTaxonomy] = None) -> pd.DataFrame:
    tax = taxonomy or SkillTaxonomy()
    df = pd.read_csv(jds_csv)
    df["jd_text"] = df["jd_text"].fillna("")

    rows = []
    for _, rec in df.iterrows():
        for hit in tax.extract(str(rec["jd_text"])):
            rows.append({
                "jd_id": rec["jd_id"],
                "skill_name": hit["skill_name"],
                "category": hit["category"],
                "matched_text": hit["matched_text"],
                "start": hit["start"],
                "end": hit["end"],
                "extractor": "regex_v1",
            })

    write_csv(rows, out_csv, EXTRACTION_FIELDS)
    n_jd_with_hit = len({r["jd_id"] for r in rows})
    logger.info("正则 baseline：%d 条 JD 产生 %d 条技能命中（JD 覆盖率 %.1f%%）",
                n_jd_with_hit, len(rows), 100 * n_jd_with_hit / max(1, len(df)))
    return pd.DataFrame(rows, columns=EXTRACTION_FIELDS)
