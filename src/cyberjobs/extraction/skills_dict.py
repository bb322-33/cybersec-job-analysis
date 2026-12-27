"""技能分类词典：加载 config/skills_taxonomy.yaml，提供正则匹配与名称归一化。

正则 baseline 与 LLM 结果归一化共用本模块，保证两条抽取路线落在同一套
canonical skill 体系上，评估才是公平的。
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from ..config import taxonomy_config


@dataclass
class SkillPattern:
    name: str          # canonical 技能名
    category: str      # 类别 code
    pattern_src: str   # 实际编译的正则源
    regex: re.Pattern


class SkillTaxonomy:
    def __init__(self, config: Optional[Dict] = None):
        cfg = config or taxonomy_config()
        self.category_names: Dict[str, str] = {
            c["code"]: c["name"] for c in cfg.get("categories", [])
        }
        self.role_families = cfg.get("role_families", [])
        self.patterns: List[SkillPattern] = []
        self._alias_to_canonical: Dict[str, str] = {}

        for item in cfg.get("skills", []):
            name, category = item["name"], item["category"]
            raw_patterns = item.get("patterns") or [name]
            self._alias_to_canonical[name.strip().lower()] = name
            for p in raw_patterns:
                if p.startswith("re:"):
                    src = p[3:]
                else:
                    src = re.escape(p)
                    self._alias_to_canonical[p.strip().lower()] = name
                try:
                    rx = re.compile(src, re.IGNORECASE)
                except re.error as e:
                    raise ValueError(f"技能 {name} 的正则无法编译: {p!r} -> {e}") from e
                self.patterns.append(SkillPattern(name, category, src, rx))

        self.canonical_names: List[str] = sorted({p.name for p in self.patterns})
        self._compact_index = {self._compact(n): n for n in self.canonical_names}
        for alias, canon in list(self._alias_to_canonical.items()):
            self._compact_index.setdefault(self._compact(alias), canon)

    @staticmethod
    def _compact(s: str) -> str:
        return re.sub(r"[\s/\\\-_+()（）.,]+", "", str(s).lower())

    def category_of(self, skill_name: str) -> str:
        for p in self.patterns:
            if p.name == skill_name:
                return p.category
        return "unknown"

    def extract(self, text: str) -> List[Dict]:
        """返回文本中命中的全部 canonical 技能（每个技能只保留首个命中位置）。"""
        if not text:
            return []
        results: List[Dict] = []
        seen = set()
        for sp in self.patterns:
            if sp.name in seen:
                continue
            m = sp.regex.search(text)
            if m:
                seen.add(sp.name)
                results.append({
                    "skill_name": sp.name,
                    "category": sp.category,
                    "matched_text": m.group(0),
                    "start": m.start(),
                    "end": m.end(),
                })
        results.sort(key=lambda x: x["start"])
        return results

    def normalize(self, raw_name: str) -> str:
        """把 LLM 输出的技能名归一化到 canonical；无法对齐时原样返回（评估计 FP）。"""
        if raw_name is None:
            return ""
        name = str(raw_name).strip()
        if not name:
            return ""
        low = name.lower()
        if low in self._alias_to_canonical:
            return self._alias_to_canonical[low]
        compact = self._compact(name)
        if compact in self._compact_index:
            return self._compact_index[compact]
        # 轻度模糊匹配（仅在高度相似时合并，避免把不同技能错误合并）
        match = difflib.get_close_matches(name, self.canonical_names, n=1, cutoff=0.90)
        return match[0] if match else name
