"""一键复现整条流水线（按顺序执行 scripts/01..07）。

用法：
    python run_all.py
    python run_all.py --skip-llm      # 跳过本地大模型步骤（无 GPU/未装 Ollama 时）
    python run_all.py --n 240         # 合成数据条数
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = [
    "scripts/01_collect.py",
    "scripts/02_clean.py",
    "scripts/03_run_regex.py",
    "scripts/04_make_annotations.py",
    "scripts/05_run_llm.py",
    "scripts/06_evaluate.py",
    "scripts/07_analyze_charts.py",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-llm", action="store_true")
    ap.add_argument("--n", type=int, default=240)
    args = ap.parse_args()

    for i, script in enumerate(SCRIPTS):
        if args.skip_llm and script.endswith("05_run_llm.py"):
            print(f"\n===== 跳过 {script}（--skip-llm）=====")
            continue
        print(f"\n===== 运行 {script} =====")
        cmd = [sys.executable, str(ROOT / script)]
        if script.endswith("01_collect.py"):
            cmd += ["--n", str(args.n)]
        ret = subprocess.run(cmd, cwd=ROOT)
        if ret.returncode != 0:
            print(f"步骤失败：{script}（exit {ret.returncode}）", file=sys.stderr)
            return ret.returncode
    print("\n全部步骤完成。图表见 reports/figures/，指标见 data/processed/metrics.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
