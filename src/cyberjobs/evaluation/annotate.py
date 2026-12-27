"""标注集构造与标注一致性（Cohen's Kappa）。

标注工作流（课程可执行）：
1. 运行 scripts/03_make_annotations.py，按岗位族分层抽样生成 annotation_queue.csv，
   其中 regex_suggestions 列是正则 baseline 的预标注，可显著降低人工成本；
2. 两名同学独立在 human_skills 列填写标准技能名（多个用 | 或 ; 分隔），
   分别另存为 annotations_human_a.csv / annotations_human_b.csv（长表 jd_id,skill_name）；
3. 用 cohen_kappa 计算一致性，分歧讨论后形成最终 gold_annotations.csv；
4. 合成数据场景下，可直接使用清洗阶段导出的 synthetic_gold_skills.csv
   （标注来源为 synthetic_generator，报告中必须说明其“模板金标”性质）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from ..config import PROCESSED_DIR
from ..extraction.skills_dict import SkillTaxonomy
from ..utils.io import write_csv
from ..utils.logging import get_logger

logger = get_logger(__name__)

QUEUE_COLUMNS = ["jd_id", "title", "city", "role_family", "jd_text",
                 "regex_suggestions", "human_skills", "annotator", "notes"]


def make_annotation_queue(jds: pd.DataFrame,
                          regex_long: Optional[pd.DataFrame],
                          n: int = 80,
                          out_path: Path | str = PROCESSED_DIR / "annotation_queue.csv",
                          seed: int = 42) -> pd.DataFrame:
    """按 role_family 分层抽样 n 条，生成带正则预标注的人工标注队列。"""
    df = jds.copy()
    n = min(n, len(df))
    # 分层抽样：各岗位族按比例分配，至少 2 条
    parts: List[pd.DataFrame] = []
    for _, group in df.groupby("role_family"):
        k = max(2, round(n * len(group) / len(df)))
        parts.append(group.sample(n=min(k, len(group)), random_state=seed))
    sampled = pd.concat(parts).drop_duplicates("jd_id").head(n)

    sugg: Dict[str, str] = {}
    if regex_long is not None and not regex_long.empty:
        sugg = (regex_long.groupby("jd_id")["skill_name"]
                .apply(lambda s: "|".join(sorted(set(s)))).to_dict())

    rows = []
    for _, r in sampled.iterrows():
        rows.append({
            "jd_id": r["jd_id"],
            "title": r.get("title", ""),
            "city": r.get("city", ""),
            "role_family": r.get("role_family", ""),
            "jd_text": r["jd_text"],
            "regex_suggestions": sugg.get(r["jd_id"], ""),
            "human_skills": "",
            "annotator": "",
            "notes": "",
        })
    write_csv(rows, out_path, QUEUE_COLUMNS)
    logger.info("标注队列已生成：%s（%d 条）", out_path, len(rows))
    return pd.DataFrame(rows, columns=QUEUE_COLUMNS)


def build_gold_from_synthetic(gold_skills_csv: Path | str,
                              out_path: Path | str = PROCESSED_DIR / "gold_annotations.csv",
                              human_csv: Optional[Path | str] = None) -> pd.DataFrame:
    """合并合成金标（若存在）与人工标注长表，生成评估使用的 gold_annotations.csv。"""
    frames = []
    p = Path(gold_skills_csv)
    if p.exists():
        syn = pd.read_csv(p)
        syn["source"] = "synthetic_generator"
        for col in ("provenance", "evidence_bullet"):
            if col not in syn.columns:
                syn[col] = ""
        frames.append(syn[["jd_id", "skill_name", "source", "provenance", "evidence_bullet"]])
    if human_csv and Path(human_csv).exists():
        human = pd.read_csv(human_csv)
        human["source"] = human.get("annotator", "human")
        human["provenance"] = "human"
        human["evidence_bullet"] = ""
        frames.append(human[["jd_id", "skill_name", "source", "provenance", "evidence_bullet"]])
    if not frames:
        raise FileNotFoundError("没有可用金标：既无合成金标，也无人工标注文件")
    gold = pd.concat(frames, ignore_index=True).drop_duplicates(["jd_id", "skill_name"])
    gold.to_csv(out_path, index=False, encoding="utf-8-sig")
    logger.info("金标集已生成：%s（%d 条 jd-skill 标注，%d 个 JD）",
                out_path, len(gold), gold["jd_id"].nunique())
    return gold


def cohen_kappa(file_a: Path | str, file_b: Path | str) -> Tuple[float, int]:
    """对两名标注者的 jd×skill 二值标注矩阵计算 Cohen's Kappa。

    返回 (kappa, 标注单元数)。skill 维度取两人出现过的技能并集。
    """
    from sklearn.metrics import cohen_kappa_score

    a = pd.read_csv(file_a)
    b = pd.read_csv(file_b)
    a_set = set(zip(a["jd_id"], a["skill_name"]))
    b_set = set(zip(b["jd_id"], b["skill_name"]))
    universe = sorted(a_set | b_set)
    vec_a = [1 if u in a_set else 0 for u in universe]
    vec_b = [1 if u in b_set else 0 for u in universe]
    if not universe:
        return 0.0, 0
    return float(cohen_kappa_score(vec_a, vec_b)), len(universe)
