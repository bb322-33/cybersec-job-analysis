"""步骤 05：运行开源大模型抽取（默认 auto 探测后端）。

前置（本地优先，任选其一）：
  路线 A（推荐，RTX 4060 8GB）：
    1. 安装 Ollama for Windows：https://ollama.com/download
    2. ollama pull qwen2.5:7b-instruct
    3. python scripts/05_run_llm.py
  路线 B：pip install torch transformers accelerate，并在 config/model.yaml
          把 backend 改成 transformers、model_path 改成本地 Qwen2.5 权重目录
  路线 C（云端兼容 API）：set OPENAI_API_KEY=... 并修改 config/model.yaml

环境不满足时本脚本不会伪造 LLM 结果，只写入 llm_run.json(status=skipped)，
步骤 06/07 会自动仅基于正则 baseline 出结果。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.config import model_config
from cyberjobs.extraction.llm_extractor import run_llm_extraction
from cyberjobs.utils.logging import get_logger

logger = get_logger("05_llm")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="",
                    choices=["", "auto", "ollama", "openai_compatible", "transformers", "none"])
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 条（调试用，0=全部）")
    ap.add_argument("--gold-only", action="store_true",
                    help="只跑合成金标覆盖的 JD（当前为 237 条），用于云端 API 对比实验以控制成本")
    ap.add_argument("--force", action="store_true", help="忽略缓存强制重新请求")
    args = ap.parse_args()

    cfg = model_config()
    if args.backend:
        cfg["backend"] = args.backend

    run_llm_extraction(limit=args.limit, force=args.force,
                       gold_only=args.gold_only, config=cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
