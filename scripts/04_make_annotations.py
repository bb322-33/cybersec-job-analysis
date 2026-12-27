"""步骤 04：构造标注集（建议在正则 baseline 之后运行，队列会带正则预标注）。

默认行为（合成数据课程演示）：
- 分层抽样 80 条生成 annotation_queue.csv（含正则预标注，供人工核对）；
- 用 synthetic_gold_skills.csv 生成 gold_annotations.csv（模板金标，需人工抽检）。

真实数据标注流程：
  1. 打开 data/processed/annotation_queue.csv，在 human_skills 列按标准技能名填写；
  2. 另存为 data/processed/annotations_human_a.csv（长表 jd_id,skill_name）；
  3. 第二名同学独立标注 annotations_human_b.csv；
  4. 运行：
     python scripts/04_make_annotations.py --human-a ...a.csv --human-b ...b.csv \
         --gold-human ...final.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.config import PROCESSED_DIR
from cyberjobs.evaluation.annotate import (build_gold_from_synthetic,
                                           cohen_kappa, make_annotation_queue)
from cyberjobs.utils.logging import get_logger

logger = get_logger("04_annotate")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=80, help="人工标注队列抽样条数")
    ap.add_argument("--human-a", default="", help="标注者 A 长表 CSV")
    ap.add_argument("--human-b", default="", help="标注者 B 长表 CSV")
    ap.add_argument("--gold-human", default="",
                    help="最终人工金标长表（jd_id,skill_name）；提供后优先于合成金标")
    ap.add_argument("--corpus", choices=["real", "all"], default="real",
                    help="标注队列抽样语料：real=仅人社部真实岗位（默认）；all=全部清洗 JD")
    args = ap.parse_args()

    jds = pd.read_csv(PROCESSED_DIR / "jds_clean.csv")
    if args.corpus == "real":
        jds = jds[jds["source"] == "site_mohrss"].copy()
        if jds.empty:
            logger.warning("真实语料为空：请先运行 01_collect.py --source mohrss 与 02_clean.py")
    regex_file = PROCESSED_DIR / "extraction_regex.csv"
    regex_long = pd.read_csv(regex_file) if regex_file.exists() else None
    if regex_long is not None and args.corpus == "real":
        regex_long = regex_long[regex_long["jd_id"].isin(set(jds["jd_id"]))]

    make_annotation_queue(jds, regex_long, n=args.n)

    if args.human_a and args.human_b:
        kappa, units = cohen_kappa(args.human_a, args.human_b)
        logger.info("双标注 Cohen's Kappa = %.4f（二元标注单元 %d 个）", kappa, units)
        (PROCESSED_DIR / "annotation_agreement.txt").write_text(
            f"cohen_kappa={kappa:.4f}\nunits={units}\n"
            f"annotator_a={args.human_a}\nannotator_b={args.human_b}\n",
            encoding="utf-8")

    if args.gold_human:
        gold = pd.read_csv(args.gold_human)
        gold.to_csv(PROCESSED_DIR / "gold_annotations.csv", index=False, encoding="utf-8-sig")
        logger.info("使用人工最终金标：%s（%d 行）", args.gold_human, len(gold))
    else:
        syn_gold = PROCESSED_DIR / "synthetic_gold_skills.csv"
        if syn_gold.exists():
            build_gold_from_synthetic(
                syn_gold, PROCESSED_DIR / "gold_annotations.csv",
                human_csv=args.human_a or None)
        else:
            logger.warning("未提供 --gold-human 且无合成金标；请先完成人工标注")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
