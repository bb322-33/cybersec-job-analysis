"""步骤 07：统计汇总并生成全部可视化图表。

产出两套结果：
1. 全量语料（合成课程样本 + 离线示例 + 真实岗位）：
   data/processed/、reports/figures/（含评估对比图 08/09）
2. 真实政府招聘网站岗位子集（site_mohrss）：
   data/processed/real/、reports/figures/real/（就业市场分析主口径）
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.analysis.charts import make_all_figures
from cyberjobs.analysis.stats import compute_stats
from cyberjobs.config import FIGURES_DIR, PROCESSED_DIR
from cyberjobs.utils.logging import get_logger

logger = get_logger("07_analyze")

if __name__ == "__main__":
    # 1) 全量语料（向后兼容原有报告图表路径）
    # 描述统计固定使用覆盖全部 JD 的正则技能表；LLM 仅在合成金标评估/08 对比图中使用。
    compute_stats(corpus="all", skill_source="regex")
    figures = make_all_figures(processed_dir=PROCESSED_DIR, figures_dir=FIGURES_DIR)
    logger.info("全量语料：生成 %d 张图表，目录 %s", len(figures), FIGURES_DIR)

    # 2) 真实岗位子集（市场分析主口径；样本过少时给出警告但不中断）
    real_stats = compute_stats(corpus="real", skill_source="regex")
    if real_stats["n_jds"] == 0:
        logger.warning("真实语料为 0：请先运行 python scripts/01_collect.py --source mohrss")
    else:
        real_fig_dir = FIGURES_DIR / "real"
        real_figures = make_all_figures(
            processed_dir=PROCESSED_DIR / "real", figures_dir=real_fig_dir)
        logger.info("真实语料：%d JD，生成 %d 张图表，目录 %s",
                    real_stats["n_jds"], len(real_figures), real_fig_dir)
