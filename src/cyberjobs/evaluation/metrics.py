"""实体级技能抽取评估：Precision / Recall / F1 与误差分类。

口径说明：
- 评估单元是 (jd_id, canonical skill) 二元组，采用集合精确匹配（技能名已归一）；
- 仅在金标覆盖的 JD 上评估；TP/FP/FN 按全部 JD 汇总后计算 micro P/R/F1；
- 同时输出按技能类别的 micro 指标与逐条误差分析，供报告“模型误差分析”使用。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from ..config import PROCESSED_DIR
from ..extraction.skills_dict import SkillTaxonomy
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _prf(tp: int, fp: int, fn: int) -> Dict[str, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4),
            "tp": tp, "fp": fp, "fn": fn}


def evaluate_skill_extraction(gold: pd.DataFrame,
                              pred: pd.DataFrame,
                              jds: Optional[pd.DataFrame] = None,
                              tax: Optional[SkillTaxonomy] = None,
                              predictor_name: str = "regex") -> Tuple[Dict, pd.DataFrame]:
    tax = tax or SkillTaxonomy()
    gold_jd_ids = set(gold["jd_id"])
    gold_sets: Dict[str, set] = (gold.groupby("jd_id")["skill_name"].apply(set).to_dict())

    if pred is None or pred.empty:
        pred_sets: Dict[str, set] = {}
    else:
        pred = pred[pred["jd_id"].isin(gold_jd_ids)]
        pred_sets = pred.groupby("jd_id")["skill_name"].apply(set).to_dict()

    tp = fp = fn = 0
    cat_counts: Dict[str, List[int]] = {}  # category -> [tp, fp, fn]
    errors: List[Dict] = []
    text_map: Dict[str, str] = {}
    if jds is not None:
        text_map = dict(zip(jds["jd_id"], jds["jd_text"].fillna("")))

    # 合成金标可携带来源（explicit_* / implicit）与证据句；人工金标无这些列
    prov_map: Dict[Tuple[str, str], str] = {}
    evid_map: Dict[Tuple[str, str], str] = {}
    if "provenance" in gold.columns:
        for _, r in gold.iterrows():
            key = (r["jd_id"], r["skill_name"])
            prov_map[key] = str(r.get("provenance") or "")
            evid_map[key] = str(r.get("evidence_bullet") or "")

    def bump(cat: str, idx: int) -> None:
        arr = cat_counts.setdefault(cat, [0, 0, 0])
        arr[idx] += 1

    def surface_info(skill: str, text: str) -> Tuple[bool, str]:
        """该技能的词典正则能否在文本中命中；返回(是否命中, 命中文本上下文)。"""
        for sp in tax.patterns:
            if sp.name != skill:
                continue
            m = sp.regex.search(text or "")
            if m:
                a, b = max(0, m.start() - 35), min(len(text), m.end() + 35)
                return True, " ".join(text[a:b].split())[:160]
        return False, ""

    for jd_id in sorted(gold_jd_ids):
        g = gold_sets.get(jd_id, set())
        pset = pred_sets.get(jd_id, set())
        text = text_map.get(jd_id, "")
        tp += len(g & pset)
        for s in g & pset:
            bump(tax.category_of(s), 0)
        for s in g - pset:
            fn += 1
            cat = tax.category_of(s)
            bump(cat, 2)
            surface_hit, snippet = surface_info(s, text)
            prov = prov_map.get((jd_id, s), "")
            evidence = evid_map.get((jd_id, s), "") or snippet
            if prov == "implicit":
                # 生成器把该技能挂在“隐性工作场景”bullet 上，文本不含标准技能名
                etype = "implicit_semantic_gap"
            elif surface_hit:
                # 文本有明确表面形式但预测器漏抽（正则属词典/流程缺陷，LLM 属模型漏召）
                etype = ("pattern_gap_unexpected" if predictor_name.startswith("regex")
                         else "model_miss_with_explicit_surface")
            elif prov:
                # 显性 bullet 挂载，但金标技能的规范名/别名未在渲染文本中出现：
                # 模板金标措辞与技能词典不对齐（合成数据特有局限）
                etype = "gold_no_surface_or_normalization_gap"
            else:
                etype = "implicit_semantic_gap"
            errors.append({"jd_id": jd_id, "skill_name": s, "direction": "FN",
                           "category": cat, "error_type": etype, "predictor": predictor_name,
                           "context": evidence[:160]})
        for s in pset - g:
            fp += 1
            cat = tax.category_of(s)
            bump(cat, 1)
            surface_hit, snippet = surface_info(s, text)
            if predictor_name.startswith("regex"):
                # 正则命中了文本，但金标未收录：多为概念边界/上下位词/通用词泛化命中
                etype = "gold_boundary_or_ambiguous_match"
            elif surface_hit:
                etype = "gold_boundary_or_normalization_disagreement"
            else:
                etype = "unsupported_hallucination"
            errors.append({"jd_id": jd_id, "skill_name": s, "direction": "FP",
                           "category": cat, "error_type": etype, "predictor": predictor_name,
                           "context": snippet})

    overall = _prf(tp, fp, fn)
    per_category = {
        tax.category_names.get(cat, cat): _prf(*vals) for cat, vals in sorted(cat_counts.items())
    }
    error_df = pd.DataFrame(errors)
    summary = {
        "n_gold_jds": len(gold_jd_ids),
        "n_gold_skill_rows": int(len(gold)),
        "predictor": predictor_name,
        "overall": overall,
        "per_category": per_category,
        "error_type_counts": (error_df.groupby(["direction", "error_type"]).size()
                              .reset_index(name="n").to_dict("records") if not error_df.empty else []),
    }
    return summary, error_df


def evaluate_fields(gold_fields_csv: Path | str, jds: pd.DataFrame) -> Dict:
    """对结构化字段（城市/学历/经验/薪资）做准确率与误差度量。"""
    path = Path(gold_fields_csv)
    if not path.exists():
        return {}
    gf = pd.read_csv(path)
    # 金标中的经验/学历是生成器原始措辞，先按与预测端相同的规则归一化再比较
    from ..cleaning.clean import normalize_education, normalize_experience
    if "experience" in gf.columns:
        gf["experience"] = gf["experience"].fillna("").map(normalize_experience)
    if "education" in gf.columns:
        gf["education"] = gf["education"].fillna("").map(normalize_education)

    df = jds.merge(gf, on="jd_id", suffixes=("", "_gold"))
    out: Dict = {"n": int(len(df))}

    for col in ["city", "education", "experience", "role_family"]:
        gcol = f"{col}_gold"
        if col in df.columns and gcol in df.columns:
            out[f"{col}_accuracy"] = round(
                float((df[col].astype(str) == df[gcol].astype(str)).mean()), 4)

    if "salary_min_k_gold" in df.columns and "salary_min_k" in df.columns:
        pred = pd.to_numeric(df["salary_min_k"], errors="coerce")
        gold = pd.to_numeric(df["salary_min_k_gold"], errors="coerce")
        mask = pred.notna() & gold.notna()
        if mask.any():
            out["salary_min_mae_k"] = round(float((pred[mask] - gold[mask]).abs().mean()), 2)
            out["salary_within_2k_ratio"] = round(float(((pred[mask] - gold[mask]).abs() <= 2).mean()), 4)
    return out


def run_full_evaluation(processed_dir: Path | str = PROCESSED_DIR) -> Dict:
    d = Path(processed_dir)
    gold_path = d / "gold_annotations.csv"
    if not gold_path.exists():
        # 退化：直接用合成金标
        alt = d / "synthetic_gold_skills.csv"
        if alt.exists():
            gold = pd.read_csv(alt)
        else:
            raise FileNotFoundError("未找到 gold_annotations.csv 或 synthetic_gold_skills.csv")
    else:
        gold = pd.read_csv(gold_path)

    jds = pd.read_csv(d / "jds_clean.csv")
    tax = SkillTaxonomy()
    results: Dict = {}

    regex_path = d / "extraction_regex.csv"
    if regex_path.exists():
        regex_pred = pd.read_csv(regex_path)
        regex_summary, regex_errors = evaluate_skill_extraction(
            gold, regex_pred, jds, tax, "regex_v1")
        results["regex"] = regex_summary
        regex_errors.sort_values(
            ["jd_id", "direction", "skill_name", "error_type"], kind="stable"
        ).to_csv(d / "error_analysis_regex.csv", index=False, encoding="utf-8-sig")

    llm_path = d / "extraction_llm.csv"
    llm_status_path = d / "llm_run.json"
    llm_ok = False
    if llm_status_path.exists():
        llm_ok = json.loads(llm_status_path.read_text(encoding="utf-8")).get("status") == "ok"
    if llm_path.exists() and llm_ok:
        llm_pred = pd.read_csv(llm_path)
        llm_summary, llm_errors = evaluate_skill_extraction(
            gold, llm_pred, jds, tax, "llm")
        results["llm"] = llm_summary
        llm_errors.sort_values(
            ["jd_id", "direction", "skill_name", "error_type"], kind="stable"
        ).to_csv(d / "error_analysis_llm.csv", index=False, encoding="utf-8-sig")
    else:
        results["llm"] = None

    results["fields"] = evaluate_fields(d / "synthetic_gold_fields.csv", jds)

    # 对比表（写 CSV 便于报告引用）
    comp_rows = []
    for name in ["regex", "llm"]:
        s = results.get(name)
        if s:
            comp_rows.append({"predictor": name, **s["overall"]})
    pd.DataFrame(comp_rows).to_csv(d / "comparison.csv", index=False, encoding="utf-8-sig")

    (d / "metrics.json").write_text(json.dumps(results, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    logger.info("评估完成：%s", json.dumps(
        {k: (v["overall"] if v else None) for k, v in results.items() if k in ("regex", "llm")},
        ensure_ascii=False))
    return results
