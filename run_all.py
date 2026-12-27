"""一键复现下游流水线（按顺序执行 scripts/01..07）。

用法：
    python run_all.py
    python run_all.py --skip-llm      # 跳过 LLM 步骤（无 GPU/未配置 API 时）
    python run_all.py --n 240         # 合成数据条数
    python run_all.py --rebuild-clean # 即使缺少本地 mohrss.jsonl 也强制重跑清洗
    python run_all.py --llm-all-corpora  # 05 不对 LLM 范围加 --gold-only（默认仅合成金标）

说明：未脱敏的 data/raw/mohrss.jsonl 不随 Git 分发。新克隆环境若缺少该文件，
默认跳过 02_clean.py，避免用仅合成/示例数据覆盖仓库已提交的 265 条真实清洗产物；
03..07 仍基于 data/processed 中已脱敏的双口径数据复现。需要从原始数据重建时，
先运行 `python scripts/01_collect.py --source mohrss`，再运行本脚本或 02_clean.py。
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
    ap.add_argument("--rebuild-clean", action="store_true",
                    help="缺少本地 mohrss.jsonl 时也强制重跑 02_clean.py")
    ap.add_argument("--llm-all-corpora", action="store_true",
                    help="允许 05 对全部清洗 JD 调用 LLM；默认 --gold-only 仅处理 237 条合成金标")
    ap.add_argument("--n", type=int, default=240)
    args = ap.parse_args()

    mohrss_raw = ROOT / "data" / "raw" / "mohrss.jsonl"
    for i, script in enumerate(SCRIPTS):
        if args.skip_llm and script.endswith("05_run_llm.py"):
            print(f"\n===== 跳过 {script}（--skip-llm）=====")
            continue
        if script.endswith("02_clean.py") and not mohrss_raw.exists() and not args.rebuild_clean:
            print(f"\n===== 跳过 {script}（未找到本地 data/raw/mohrss.jsonl）=====")
            print("为避免覆盖仓库已提交的真实清洗产物，默认保留 data/processed。")
            print("如需从原始数据重建，请先运行：python scripts/01_collect.py --source mohrss")
            print("或显式使用 --rebuild-clean（注意：此时真实语料不会进入清洗输出）。")
            continue
        print(f"\n===== 运行 {script} =====")
        cmd = [sys.executable, str(ROOT / script)]
        if script.endswith("01_collect.py"):
            cmd += ["--n", str(args.n)]
        if script.endswith("05_run_llm.py") and not args.llm_all_corpora:
            cmd += ["--gold-only"]
        ret = subprocess.run(cmd, cwd=ROOT)
        if ret.returncode != 0:
            print(f"步骤失败：{script}（exit {ret.returncode}）", file=sys.stderr)
            return ret.returncode
    print("\n全部步骤完成。图表见 reports/figures/，指标见 data/processed/metrics.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
