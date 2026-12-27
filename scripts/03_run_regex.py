"""步骤 03：运行正则 + 技能词典 baseline 抽取。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.extraction.regex_baseline import run_regex_extraction

if __name__ == "__main__":
    run_regex_extraction()
