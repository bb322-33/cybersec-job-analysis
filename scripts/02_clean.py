"""步骤 02：清洗、脱敏、结构化、去重。

读取 data/raw/*.jsonl，输出：
- data/processed/jds_clean.csv          清洗后标准数据集
- data/processed/synthetic_gold_*.csv   合成数据自带金标（若有）
- data/processed/cleaning_report.json    清洗/脱敏/去重统计
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.cleaning.clean import run_cleaning
from cyberjobs.utils.logging import get_logger

logger = get_logger("02_clean")

if __name__ == "__main__":
    report = run_cleaning()
    logger.info("清洗报告：%s", report)
