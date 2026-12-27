"""步骤 06：在金标集上评估正则 baseline 与 LLM，输出 P/R/F1、对比表与误差分析。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.config import PROCESSED_DIR
from cyberjobs.evaluation.metrics import run_full_evaluation
from cyberjobs.utils.logging import get_logger

logger = get_logger("06_evaluate")

if __name__ == "__main__":
    results = run_full_evaluation()
    for name in ("regex", "llm"):
        s = results.get(name)
        if s:
            o = s["overall"]
            logger.info("%-6s P=%.3f R=%.3f F1=%.3f (TP=%d FP=%d FN=%d)",
                        name, o["precision"], o["recall"], o["f1"],
                        o["tp"], o["fp"], o["fn"])
        else:
            logger.info("%-6s 未运行（先完成步骤 05 的本地模型配置）", name)
    if results.get("fields"):
        logger.info("结构化字段评估：%s", json.dumps(results["fields"], ensure_ascii=False))
    logger.info("明细见 %s", PROCESSED_DIR / "metrics.json")
