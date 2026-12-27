"""统一日志：同时输出到控制台和 logs/run.log。"""
from __future__ import annotations

import logging
import sys

from ..config import LOGS_DIR

_CONFIGURED = set()


def get_logger(name: str = "cyberjobs") -> logging.Logger:
    logger = logging.getLogger(name)
    if name in _CONFIGURED:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                            datefmt="%H:%M:%S")
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    fh = logging.FileHandler(LOGS_DIR / "run.log", encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.propagate = False
    _CONFIGURED.add(name)
    return logger
