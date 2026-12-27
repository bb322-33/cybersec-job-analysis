"""步骤 01：数据采集。

用法：
  python scripts/01_collect.py                      # 采集全部已启用来源（默认合成240 + 离线示例）
  python scripts/01_collect.py --source synthetic --n 240
  python scripts/01_collect.py --source demo-fixture
  python scripts/01_collect.py --source external     # 导入 data/external 下已配置的公开数据集
  python scripts/01_collect.py --source targets      # 采集 sources.yaml 中 enabled 的合规目标
  python scripts/01_collect.py --source mohrss      # 采集中国公共招聘网（人社部）真实公开岗位
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyberjobs.collection.dataset_import import import_all_enabled
from cyberjobs.collection.generic_sites import collect_demo_fixture, collect_enabled_targets
from cyberjobs.collection.mohrss import collect_mohrss
from cyberjobs.collection.synthetic import generate
from cyberjobs.config import RAW_DIR, sources_config
from cyberjobs.utils.io import write_jsonl
from cyberjobs.utils.logging import get_logger

logger = get_logger("01_collect")


def main() -> int:
    parser = argparse.ArgumentParser(description="JD 数据采集")
    parser.add_argument("--source", default="all",
                        choices=["all", "synthetic", "demo-fixture", "external",
                                 "targets", "mohrss"])
    parser.add_argument("--n", type=int, default=None, help="合成数据条数（默认取配置 240）")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-pages", type=int, default=None,
                        help="mohrss：每个关键词最多抓取页数（默认取配置 3）")
    args = parser.parse_args()

    cfg = sources_config()
    source = args.source

    if source in ("all", "synthetic"):
        n = args.n or cfg.get("synthetic", {}).get("n_records", 240)
        rows = generate(n_records=n, seed=args.seed)
        p = RAW_DIR / "synthetic.jsonl"
        write_jsonl(rows, p)
        logger.info("写入 %d 条合成 JD -> %s", len(rows), p)

    if source in ("all", "demo-fixture"):
        rows = collect_demo_fixture()
        if rows:
            p = RAW_DIR / "demo_fixture.jsonl"
            write_jsonl(rows, p)
            logger.info("写入 %d 条离线示例 JD -> %s", len(rows), p)

    if source in ("all", "external"):
        rows = import_all_enabled()
        if rows:
            p = RAW_DIR / "external.jsonl"
            write_jsonl(rows, p)
            logger.info("写入 %d 条公开数据集 JD -> %s", len(rows), p)
        else:
            logger.info("没有启用/就位的外部数据集（将跳过；下载指引见 data/external/README.md）")

    if source in ("all", "targets"):
        rows = collect_enabled_targets()
        if rows:
            p = RAW_DIR / "targets.jsonl"
            write_jsonl(rows, p)
            logger.info("写入 %d 条定向采集 JD -> %s", len(rows), p)
        else:
            logger.info("没有启用的定向 target（sources.yaml 中默认 enabled:false）")

    if source == "mohrss":
        # 真实政府招聘网站采集需要联网；不放入默认 all，保证离线一键复现不依赖外部站点
        rows = collect_mohrss(max_pages_per_keyword=args.max_pages)
        if not rows:
            logger.warning("mohrss 未采集到任何记录（站点结构变化或网络问题）")

    logger.info("步骤 01 完成，原始数据目录：%s", RAW_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
