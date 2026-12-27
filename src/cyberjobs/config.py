"""项目路径与 YAML 配置加载（所有脚本统一从这里取路径，避免相对路径混乱）。"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml

# src/cyberjobs/config.py -> 上溯三级即项目根目录
ROOT: Path = Path(__file__).resolve().parents[2]
CONFIG_DIR: Path = ROOT / "config"
DATA_DIR: Path = ROOT / "data"
RAW_DIR: Path = DATA_DIR / "raw"
INTERIM_DIR: Path = DATA_DIR / "interim"
LLM_RAW_DIR: Path = INTERIM_DIR / "llm_raw"
PROCESSED_DIR: Path = DATA_DIR / "processed"
EXTERNAL_DIR: Path = DATA_DIR / "external"
SAMPLE_SITES_DIR: Path = DATA_DIR / "sample_sites"
REPORTS_DIR: Path = ROOT / "reports"
FIGURES_DIR: Path = REPORTS_DIR / "figures"
LOGS_DIR: Path = ROOT / "logs"

for _d in (RAW_DIR, INTERIM_DIR, LLM_RAW_DIR, PROCESSED_DIR,
           EXTERNAL_DIR, FIGURES_DIR, LOGS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# 清洗后标准 JD 表字段（同时也是各采集器输出的目标 schema）
JD_FIELDS = [
    "jd_id", "source", "source_url", "collected_at",
    "title", "company", "city",
    "salary_text", "salary_min_k", "salary_max_k",
    "experience", "education", "role_family",
    "jd_text", "text_hash", "redaction_count", "is_synthetic",
]

# 技能抽取长表字段
EXTRACTION_FIELDS = ["jd_id", "skill_name", "category", "matched_text", "start", "end", "extractor"]


def load_yaml(filename: str) -> Dict[str, Any]:
    """从 config/ 目录加载 YAML；也允许传入绝对/相对路径。"""
    path = Path(filename)
    if not path.is_absolute():
        path = CONFIG_DIR / filename
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def taxonomy_config() -> Dict[str, Any]:
    return load_yaml("skills_taxonomy.yaml")


def sources_config() -> Dict[str, Any]:
    return load_yaml("sources.yaml")


def model_config() -> Dict[str, Any]:
    return load_yaml("model.yaml")
