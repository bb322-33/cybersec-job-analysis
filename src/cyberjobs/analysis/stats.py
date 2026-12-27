"""汇总统计：岗位/城市/薪资/学历/经验分布、技能频次、共现、聚类。

支持两个语料口径：
- ``corpus="all"``（默认）：清洗后的全部 JD（合成课程样本 + 离线示例 + 真实采集），
  用于流水线整体验证与合成金标评估配套统计；
- ``corpus="real"``：仅 ``source == site_mohrss`` 的真实政府招聘网站岗位，
  输出到 ``data/processed/real/`` 与 ``reports/figures/real/``，
  用于就业市场分析章节，避免合成数据分布污染真实市场结论。

结果写入 data/processed 表与 stats_summary.json，供可视化脚本与报告引用
（报告中的数字应来自这里，保证可复现）。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

from ..config import PROCESSED_DIR, REPORTS_DIR
from ..extraction.cluster import (cluster_skills, cooccurrence_matrix,
                                  skill_by_role, skill_doc_frequency)
from ..extraction.skills_dict import SkillTaxonomy
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _records(series: pd.Series) -> list:
    return [{"name": str(k), "value": int(v)} for k, v in series.items()]


def _salary_midpoint(jds: pd.DataFrame) -> pd.Series:
    """薪资中点（K/月）。

    政府站部分岗位只有下限（salary_max_k 为空，语义为“X 元以上”），
    此时用下限作为保守中点，并在 stats 中记录仅下限条数；
    若上下限都在则取算术平均。
    """
    lo = pd.to_numeric(jds["salary_min_k"], errors="coerce")
    hi = pd.to_numeric(jds["salary_max_k"], errors="coerce")
    mid = ((lo.fillna(hi) + hi.fillna(lo)) / 2)
    return mid


def compute_stats(processed_dir: Path | str = PROCESSED_DIR,
                  *, corpus: str = "all",
                  skill_source: str = "regex") -> Dict:
    """计算统计指标。

    Parameters
    ----------
    corpus:
        ``"all"`` 或 ``"real"``（仅 site_mohrss 真实岗位）。
    skill_source:
        描述统计使用的技能表来源。默认 ``"regex"``：正则结果覆盖全部 506 条
        清洗 JD，适合真实市场频次/共现/聚类。``"auto"`` 保持历史行为（若 LLM
        状态成功则优先 LLM），``"llm"`` 显式使用 LLM 表。注意 gold-only LLM
        实验只覆盖 237 条合成金标，不能用于真实语料的市场描述统计。
    """
    if corpus not in ("all", "real"):
        raise ValueError("corpus 仅支持 'all' / 'real'")
    if skill_source not in ("regex", "llm", "auto"):
        raise ValueError("skill_source 仅支持 'regex' / 'llm' / 'auto'")
    d_root = Path(processed_dir)
    d = d_root if corpus == "all" else d_root / "real"
    d.mkdir(parents=True, exist_ok=True)
    fig_dir = REPORTS_DIR / "figures" if corpus == "all" else REPORTS_DIR / "figures" / "real"
    fig_dir.mkdir(parents=True, exist_ok=True)

    tax = SkillTaxonomy()
    jds_all = pd.read_csv(d_root / "jds_clean.csv")
    if corpus == "real":
        jds = jds_all[jds_all["source"] == "site_mohrss"].copy()
    else:
        jds = jds_all.copy()
    jds["salary_mid_k"] = _salary_midpoint(jds)
    jds.to_csv(d / "jds_clean.csv", index=False, encoding="utf-8-sig")

    # 描述统计的技能来源默认正则：它覆盖全量 JD；LLM 表可能只是 gold-only 实验产物。
    llm_status_file = d_root / "llm_run.json"
    llm_ok = False
    if llm_status_file.exists():
        llm_ok = json.loads(llm_status_file.read_text(encoding="utf-8")).get("status") == "ok"

    if skill_source == "llm":
        use_llm = (d_root / "extraction_llm.csv").exists()
    elif skill_source == "auto":
        use_llm = llm_ok and (d_root / "extraction_llm.csv").exists()
    else:
        use_llm = False

    skills_file = d_root / ("extraction_llm.csv" if use_llm else "extraction_regex.csv")
    skills_all = pd.read_csv(skills_file) if skills_file.exists() else pd.DataFrame()
    if not skills_all.empty:
        skills = skills_all[skills_all["jd_id"].isin(set(jds["jd_id"]))].copy()
    else:
        skills = skills_all
    skill_source = "llm" if use_llm else "regex_baseline"

    freq = skill_doc_frequency(skills, tax)
    freq.to_csv(d / "skill_frequency.csv", index=False, encoding="utf-8-sig")

    role_table = skill_by_role(skills, jds)
    role_table.to_csv(d / "skill_by_role.csv", encoding="utf-8-sig")

    top_names, mat = cooccurrence_matrix(skills, top_n=18)
    pd.DataFrame(mat, index=top_names, columns=top_names).to_csv(
        d / "cooccurrence_matrix.csv", encoding="utf-8-sig")

    cluster_df, clusters, sil = cluster_skills(skills)
    cluster_df.to_csv(d / "skill_clusters.csv", index=False, encoding="utf-8-sig")

    role_name_map = {r["code"]: r["name"] for r in tax.role_families}
    # 先映射再计数，避免多个未知 code 折叠成同一个字典键导致计数丢失
    role_dist_named = (jds["role_family"].fillna("other")
                       .map(lambda k: role_name_map.get(k, "其他/未分类"))
                       .value_counts())

    city_dist = jds["city"].replace("", np.nan).dropna().value_counts().head(15)
    edu_dist = jds["education"].fillna("未知").replace("", "未知").value_counts()
    exp_dist = jds["experience"].fillna("未知").replace("", "未知").value_counts()

    salary_by_role = (jds.dropna(subset=["salary_mid_k"])
                      .groupby("role_family")["salary_mid_k"]
                      .agg(["count", "median", "mean"]).round(1))
    salary_by_role.index = [role_name_map.get(i, i) for i in salary_by_role.index]
    salary_by_role.to_csv(d / "salary_by_role.csv", encoding="utf-8-sig")

    category_dist = (freq.groupby("category")["doc_count"].sum()
                     .sort_values(ascending=False))
    category_dist_named = pd.Series(
        {tax.category_names.get(k, k): int(v) for k, v in category_dist.items()})

    salary_valid = jds["salary_mid_k"].dropna()
    lower_only = int((pd.to_numeric(jds["salary_max_k"], errors="coerce").isna()
                      & pd.to_numeric(jds["salary_min_k"], errors="coerce").notna()).sum())
    stats = {
        "corpus": corpus,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "n_jds": int(len(jds)),
        "n_synthetic": int(jds["is_synthetic"].fillna(False).astype(bool).sum())
        if "is_synthetic" in jds else 0,
        "n_real": int((~jds["is_synthetic"].fillna(False).astype(bool)).sum())
        if "is_synthetic" in jds else int(len(jds)),
        "sources": jds["source"].value_counts().to_dict(),
        "skill_source": skill_source,
        "n_unique_skills": int(freq.shape[0]),
        "n_skill_mentions": int(len(skills)),
        "role_distribution": _records(role_dist_named),
        "city_top15": _records(city_dist),
        "education_distribution": _records(edu_dist),
        "experience_distribution": _records(exp_dist),
        "salary_overall": {
            "median_k_month": float(salary_valid.median()) if not salary_valid.empty else None,
            "mean_k_month": round(float(salary_valid.mean()), 1) if not salary_valid.empty else None,
            "p25_k": float(salary_valid.quantile(0.25)) if not salary_valid.empty else None,
            "p75_k": float(salary_valid.quantile(0.75)) if not salary_valid.empty else None,
            "n_with_salary": int(len(salary_valid)),
            "n_lower_bound_only": lower_only,
            "note": "政府站部分岗位仅公布薪资下限（X元以上），其下限值被保守地作为中点参与统计",
        },
        "salary_by_role": json.loads(salary_by_role.to_json(force_ascii=False)),
        "top_skills": freq.head(30).to_dict("records"),
        "category_distribution": _records(category_dist_named),
        "skill_clusters": {str(k): v for k, v in clusters.items()},
        "cluster_silhouette": sil,
        "cooccurrence_top18": top_names,
    }

    # 评估指标仅挂在全量语料（合成金标评估）上
    if corpus == "all":
        metrics_file = d_root / "metrics.json"
        if metrics_file.exists():
            stats["metrics"] = json.loads(metrics_file.read_text(encoding="utf-8"))

    out = fig_dir / "stats_summary.json"
    out.write_text(json.dumps(stats, ensure_ascii=False, indent=2, default=str),
                   encoding="utf-8")
    (d / "stats_summary.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    logger.info("统计完成[%s]：%d JD，技能来源=%s，唯一技能=%d",
                corpus, stats["n_jds"], skill_source, stats["n_unique_skills"])
    return stats
