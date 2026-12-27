"""可视化：生成报告所需全部 PNG 图表到 reports/figures/。

中文字体按 Microsoft YaHei / SimHei / Noto Sans CJK 顺序自动选择，
避免 Windows 上 matplotlib 中文显示成方框。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager

from ..config import FIGURES_DIR, PROCESSED_DIR
from ..utils.logging import get_logger

logger = get_logger(__name__)


def setup_chinese_font() -> str:
    candidates = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC",
                  "Source Han Sans SC", "PingFang SC", "Arial Unicode MS"]
    installed = {f.name for f in font_manager.fontManager.ttflist}
    chosen = next((c for c in candidates if c in installed), "DejaVu Sans")
    plt.rcParams["font.sans-serif"] = [chosen] + candidates
    plt.rcParams["axes.unicode_minus"] = False
    return chosen


def _save(fig, name: str) -> str:
    path = FIGURES_DIR / name
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    logger.info("图表已生成: %s", path.name)
    return str(path)


def _barh(labels: List[str], values: List[float], title: str, xlabel: str,
          filename: str, color: str = "#3b6fb6", top: int | None = None):
    if top:
        labels, values = labels[:top], values[:top]
    fig, ax = plt.subplots(figsize=(9, max(3.2, 0.42 * len(labels))))
    y = np.arange(len(labels))[::-1]
    ax.barh(y, values, color=color, alpha=0.88)
    ax.set_yticks(y, labels, fontsize=9)
    for yi, v in zip(y, values):
        ax.text(v, yi, f" {v:g}", va="center", fontsize=8)
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.set_xlabel(xlabel)
    ax.spines[["top", "right"]].set_visible(False)
    return _save(fig, filename)


def make_all_figures(processed_dir: Path | str = PROCESSED_DIR,
                     figures_dir: Path | str = FIGURES_DIR) -> List[str]:
    d = Path(processed_dir)
    global FIGURES_DIR
    FIGURES_DIR = Path(figures_dir)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    font = setup_chinese_font()
    logger.info("matplotlib 中文字体: %s", font)
    made: List[str] = []

    stats = json.loads((d / "stats_summary.json").read_text(encoding="utf-8"))

    llm_label = "LLM"
    llm_run_path = d / "llm_run.json"
    if llm_run_path.exists():
        try:
            llm_run = json.loads(llm_run_path.read_text(encoding="utf-8"))
            if llm_run.get("status") == "ok":
                backend = llm_run.get("backend", "")
                model = llm_run.get("model", "")
                backend_cn = {
                    "ollama": "本地LLM",
                    "transformers": "本地LLM",
                    "openai_compatible": "云端LLM",
                }.get(backend, "LLM")
                llm_label = f"{backend_cn}（{model}）" if model else backend_cn
        except (json.JSONDecodeError, OSError):
            pass

    # 1. 岗位族分布
    rd = stats["role_distribution"]
    made.append(_barh([x["name"] for x in rd], [x["value"] for x in rd],
                      "岗位族 JD 数量分布", "JD 数量", "01_role_distribution.png", "#2f6f4f"))

    # 2. 城市 Top15
    city = stats["city_top15"]
    made.append(_barh([x["name"] for x in city][::-1], [x["value"] for x in city][::-1],
                      "JD 城市分布 Top15", "JD 数量", "02_city_top15.png", "#3b6fb6", top=15))

    # 3. 各岗位族薪资箱线图
    jds = pd.read_csv(d / "jds_clean.csv")
    _lo = pd.to_numeric(jds["salary_min_k"], errors="coerce")
    _hi = pd.to_numeric(jds["salary_max_k"], errors="coerce")
    # 仅下限（X元以上）时用下限作为保守中点
    jds["salary_mid_k"] = (_lo.fillna(_hi) + _hi.fillna(_lo)) / 2
    salary = jds.dropna(subset=["salary_mid_k"])
    if not salary.empty:
        role_name = {r["code"]: r["name"] for r in
                     __import__("cyberjobs.extraction.skills_dict", fromlist=["SkillTaxonomy"])
                     .SkillTaxonomy().role_families}
        data, labels = [], []
        for code, grp in salary.groupby("role_family"):
            vals = grp["salary_mid_k"].values
            if len(vals) >= 3:
                data.append(vals)
                labels.append(role_name.get(code, code))
        order = np.argsort([np.median(x) for x in data])[::-1]
        data = [data[i] for i in order]
        labels = [labels[i] for i in order]
        fig, ax = plt.subplots(figsize=(10, 5.2))
        bp = ax.boxplot(data, vert=False, patch_artist=True, showfliers=False)
        ax.set_yticks(range(1, len(labels) + 1), labels, fontsize=9)
        for patch in bp["boxes"]:
            patch.set_facecolor("#9dbfe0")
        ax.set_title("各岗位族月薪估计值分布（K/月；区间中点或保守下限，不含离群点）",
                     fontsize=13, fontweight="bold")
        ax.set_xlabel("月薪估计值（千元 K）")
        ax.grid(axis="x", alpha=0.3)
        made.append(_save(fig, "03_salary_by_role_box.png"))

    # 4. 学历 + 经验
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    edu = stats["education_distribution"]
    axes[0].bar([x["name"] for x in edu], [x["value"] for x in edu], color="#7a5ea8", alpha=0.85)
    axes[0].set_title("学历要求分布", fontweight="bold")
    axes[0].tick_params(axis="x", rotation=35, labelsize=9)
    for i, x in enumerate(edu):
        axes[0].text(i, x["value"], str(x["value"]), ha="center", va="bottom", fontsize=8)
    exp = stats["experience_distribution"]
    axes[1].bar([x["name"] for x in exp], [x["value"] for x in exp], color="#c0793b", alpha=0.85)
    axes[1].set_title("经验要求分布", fontweight="bold")
    axes[1].tick_params(axis="x", rotation=35, labelsize=9)
    for i, x in enumerate(exp):
        axes[1].text(i, x["value"], str(x["value"]), ha="center", va="bottom", fontsize=8)
    made.append(_save(fig, "04_education_experience.png"))

    # 5. 高频技能 Top25
    top = stats["top_skills"][:25][::-1]
    made.append(_barh([x["skill_name"] for x in top], [x["doc_count"] for x in top],
                      "高频技能 Top25（按覆盖 JD 数）", "覆盖 JD 数",
                      "05_skill_top25.png", "#b6433b"))

    # 6. 技能类别分布
    cat = stats["category_distribution"][::-1]
    made.append(_barh([x["name"] for x in cat], [x["value"] for x in cat],
                      "各技能类别命中总频次", "命中次数",
                      "06_skill_category.png", "#4a8f6b"))

    # 7. 共现热力图
    cm_file = d / "cooccurrence_matrix.csv"
    if cm_file.exists():
        cm = pd.read_csv(cm_file, index_col=0)
        if cm.empty or cm.shape[0] == 0 or cm.shape[1] == 0:
            fig, ax = plt.subplots(figsize=(9, 4.5))
            ax.axis("off")
            ax.text(0.5, 0.5, "当前语料的技能共现数据不足", ha="center", va="center",
                    fontsize=14, fontweight="bold", color="#666")
            made.append(_save(fig, "07_cooccurrence_heatmap.png"))
        else:
            fig, ax = plt.subplots(figsize=(10.5, 8.5))
            im = ax.imshow(cm.values, cmap="Blues")
            ax.set_xticks(range(len(cm.columns)), cm.columns, rotation=55, ha="right", fontsize=8)
            ax.set_yticks(range(len(cm.index)), cm.index, fontsize=8)
            thresh = cm.values.max() / 2 if cm.values.size and cm.values.max() else 1
            for i in range(len(cm.index)):
                for j in range(len(cm.columns)):
                    v = cm.values[i, j]
                    if v:
                        ax.text(j, i, str(v), ha="center", va="center", fontsize=7,
                                color="white" if v > thresh else "#333")
            fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="共现 JD 数")
            ax.set_title("Top18 技能共现矩阵", fontsize=13, fontweight="bold")
            made.append(_save(fig, "07_cooccurrence_heatmap.png"))

    # 8. P/R/F1 对比
    metrics = stats.get("metrics", {})
    comp = []
    for name, label in [("regex", "正则Baseline"), ("llm", llm_label)]:
        s = metrics.get(name)
        if s:
            o = s["overall"]
            comp.append((label, o["precision"], o["recall"], o["f1"]))
    if comp:
        labels = [c[0] for c in comp]
        x = np.arange(3)
        w = 0.36
        fig, ax = plt.subplots(figsize=(7.5, 4.6))
        for i, c in enumerate(comp):
            vals = c[1:4]
            bars = ax.bar(x + (i - 0.5) * w, vals, w, label=c[0],
                          color=["#3b6fb6", "#b6433b"][i % 2], alpha=0.88)
            ax.bar_label(bars, fmt="%.3f", fontsize=8, padding=2)
        llm_present = len(comp) > 1
        ax.set_xticks(x, ["Precision", "Recall", "F1"])
        ax.set_ylim(0, 1.08)
        ax.set_ylabel("分数")
        if llm_present:
            ax.set_title(f"技能抽取：正则 Baseline vs {llm_label}", fontweight="bold")
        else:
            ax.set_title("技能抽取 P/R/F1：正则 Baseline（LLM 尚未成功运行）", fontweight="bold")
            fig.text(0.5, 0.01,
                     "未检测到成功的 LLM 抽取结果：配置 Ollama 或 OpenAI 兼容 API 后\n"
                     "依次运行 scripts/05_run_llm.py、06_evaluate.py、07_analyze_charts.py 即可补齐对比",
                     ha="center", fontsize=8, color="#666")
            fig.subplots_adjust(bottom=0.18)
        ax.legend()
        ax.grid(axis="y", alpha=0.3)
        made.append(_save(fig, "08_metrics_comparison.png"))

    # 9. 误差类型分布
    err_frames = []
    for fname, label in [("error_analysis_regex.csv", "正则"),
                         ("error_analysis_llm.csv", "LLM")]:
        fp = d / fname
        if fp.exists():
            e = pd.read_csv(fp)
            if not e.empty:
                e["predictor_label"] = label
                err_frames.append(e)
    if err_frames:
        err = pd.concat(err_frames)
        tab = (err.groupby(["predictor_label", "error_type"]).size()
               .reset_index(name="n"))
        pivot = tab.pivot(index="error_type", columns="predictor_label", values="n").fillna(0)
        # 按误差总量升序，使最大类显示在 barh 最上方
        pivot = pivot.loc[pivot.sum(axis=1).sort_values(ascending=True).index]
        err_labels_cn = {
            "implicit_semantic_gap": "隐性语义缺口（文本无标准表面形式）",
            "gold_no_surface_or_normalization_gap": "金标无表面形式/措辞不对齐（模板金标局限）",
            "pattern_gap_unexpected": "词典规则漏匹配（需修正则）",
            "model_miss_with_explicit_surface": "LLM 显性文本漏抽",
            "gold_boundary_or_ambiguous_match": "边界/歧义/金标遗漏导致的 FP",
            "gold_boundary_or_normalization_disagreement": "归一化或标注边界分歧",
            "unsupported_hallucination": "无文本依据的幻觉 FP",
        }
        pivot.index = [err_labels_cn.get(i, i) for i in pivot.index]
        fig, ax = plt.subplots(figsize=(11.5, max(3.6, 0.62 * len(pivot))))
        y = np.arange(len(pivot))
        w = 0.38
        cols = list(pivot.columns)
        ax.barh(y - w / 2, pivot[cols[0]], height=w, label=cols[0], color="#3b6fb6", alpha=0.88)
        if len(cols) > 1:
            ax.barh(y + w / 2, pivot[cols[1]], height=w, label=cols[1], color="#b6433b", alpha=0.88)
        ax.set_yticks(y, pivot.index, fontsize=9)
        ax.set_xlabel("误差条数")
        ax.set_title("抽取误差类型分布（FP/FN 归因）", fontweight="bold")
        ax.legend()
        made.append(_save(fig, "09_error_analysis.png"))

    logger.info("共生成 %d 张图表", len(made))
    return made
