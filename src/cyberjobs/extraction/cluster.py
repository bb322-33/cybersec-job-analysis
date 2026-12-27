"""技能频次、共现网络与聚类统计。

“技能聚类统计”在这里落地：
1. 文档频次（多少 JD 提到某技能）与岗位族交叉表；
2. 技能共现矩阵（同一 JD 内成对出现）；
3. 基于“技能 × JD”二值向量的 KMeans 聚类，用轮廓系数在小范围选 k，
   输出每个技能的簇编号与簇内高频技能，供报告解释技能族群（如“网络基础族”
   “攻防实战族”“AI 安全新兴族”）。
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score


def skill_doc_frequency(skills: pd.DataFrame, tax=None) -> pd.DataFrame:
    if skills.empty:
        return pd.DataFrame(columns=["skill_name", "category", "doc_count"])
    freq = (skills.groupby("skill_name")["jd_id"].nunique()
            .reset_index(name="doc_count")
            .sort_values("doc_count", ascending=False))
    if tax is not None:
        freq["category"] = freq["skill_name"].map(lambda x: tax.category_of(x))
    else:
        cat = skills.drop_duplicates("skill_name").set_index("skill_name")["category"]
        freq["category"] = freq["skill_name"].map(cat)
    return freq.reset_index(drop=True)


def skill_by_role(skills: pd.DataFrame, jds: pd.DataFrame) -> pd.DataFrame:
    merged = skills.merge(jds[["jd_id", "role_family"]], on="jd_id", how="left")
    pivot = (merged.groupby(["skill_name", "role_family"])["jd_id"].nunique()
             .reset_index(name="n"))
    table = pivot.pivot(index="skill_name", columns="role_family", values="n").fillna(0).astype(int)
    table["total"] = table.sum(axis=1)
    return table.sort_values("total", ascending=False)


def cooccurrence_matrix(skills: pd.DataFrame, top_n: int = 20) -> Tuple[List[str], np.ndarray]:
    """返回 top_n 高频技能名单与对称共现计数矩阵。"""
    top = (skills.groupby("skill_name")["jd_id"].nunique()
           .sort_values(ascending=False).head(top_n).index.tolist())
    jd_skills = skills[skills["skill_name"].isin(top)].groupby("jd_id")["skill_name"].apply(set)
    idx = {s: i for i, s in enumerate(top)}
    mat = np.zeros((len(top), len(top)), dtype=int)
    for skill_set in jd_skills:
        for a in skill_set:
            for b in skill_set:
                if a != b:
                    mat[idx[a], idx[b]] += 1
    return top, mat


def cluster_skills(skills: pd.DataFrame,
                   k_range: range = range(4, 11),
                   random_state: int = 42) -> Tuple[pd.DataFrame, Dict[int, List[str]], float]:
    """对技能做 KMeans 聚类。

    向量：每个技能对应其在各 JD 中的出现向量（技能×JD），
    共同出现模式相近的技能会被聚到一起。
    """
    if skills.empty:
        return pd.DataFrame(columns=["skill_name", "cluster"]), {}, 0.0

    jd_ids = sorted(skills["jd_id"].unique())
    jd_index = {j: i for i, j in enumerate(jd_ids)}
    skill_names = sorted(skills["skill_name"].unique())
    skill_index = {s: i for i, s in enumerate(skill_names)}
    X = np.zeros((len(skill_names), len(jd_ids)), dtype=np.int8)
    for _, r in skills.iterrows():
        X[skill_index[r["skill_name"]], jd_index[r["jd_id"]]] = 1

    # 过滤文档频次过低的技能，避免稀疏噪声（至少出现在 2 条 JD）
    doc_freq = X.sum(axis=1)
    keep = np.where(doc_freq >= 2)[0]
    if len(keep) < 6:
        keep = np.where(doc_freq >= 1)[0]
    Xk = X[keep]
    names_k = [skill_names[i] for i in keep]

    best_k, best_score, best_labels = None, -1.0, None
    n_samples = Xk.shape[0]
    for k in k_range:
        if k >= n_samples:
            break
        km = KMeans(n_clusters=k, n_init=10, random_state=random_state)
        labels = km.fit_predict(Xk)
        if len(set(labels)) < 2:
            continue
        score = silhouette_score(Xk, labels, metric="cosine")
        if score > best_score:
            best_k, best_score, best_labels = k, score, labels

    if best_labels is None:
        # 数据量过小时全部归为一簇
        best_k, best_labels, best_score = 1, np.zeros(len(names_k), dtype=int), 0.0

    result = pd.DataFrame({"skill_name": names_k, "cluster": best_labels})
    clusters: Dict[int, List[str]] = {}
    freq = dict(zip(skills.groupby("skill_name")["jd_id"].nunique().index,
                    skills.groupby("skill_name")["jd_id"].nunique().values))
    for c in sorted(set(best_labels)):
        members = result[result["cluster"] == c]["skill_name"].tolist()
        members.sort(key=lambda s: freq.get(s, 0), reverse=True)
        clusters[int(c)] = members[:15]
    return result, clusters, round(float(best_score), 3)
