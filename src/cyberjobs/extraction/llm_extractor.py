"""开源大模型 JD 信息抽取。

支持三种后端（config/model.yaml 切换，默认 auto 探测）：
1. ollama            本地 Ollama 服务 + Qwen2.5/Llama 等开源模型（优先，作业要求本地）
2. openai_compatible OpenAI 兼容接口（DeepSeek/通义/Kimi 等，无本地环境时的替代方案）
3. transformers      本机 transformers + torch 直接加载 Qwen2.5 权重

设计要点：
- Prompt 中注入技能词典 canonical 列表，要求模型输出受约束 JSON，禁止编造；
- 输出技能名经 SkillTaxonomy.normalize 归一，与正则 baseline 共用评估口径；
- 每条 JD 的原始模型返回缓存到 data/interim/llm_raw/，支持断点续跑与复现核查；
- 环境不具备时不伪造结果：写入 status=skipped 的 llm_run.json 并给出操作指引。
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests

from ..config import (EXTRACTION_FIELDS, LLM_RAW_DIR, PROCESSED_DIR,
                      model_config)
from ..utils.io import write_csv
from ..utils.logging import get_logger
from .skills_dict import SkillTaxonomy

logger = get_logger(__name__)

SKILL_SCHEMA_HINT = {
    "job_title": "字符串，岗位名称",
    "city": "字符串，工作城市，未知为空字符串",
    "experience_min_years": "整数或null，最低年限",
    "education": "大专/本科/硕士/博士/学历不限/未知",
    "skills": [{"name": "技能名称（优先使用标准技能名）", "type": "technical/certificate/soft"}],
    "responsibilities": ["岗位职责原文要点"],
    "requirements": ["任职要求原文要点"],
}


def build_messages(jd_text: str, tax: SkillTaxonomy, max_chars: int = 6000) -> List[Dict[str, str]]:
    catalog_lines = []
    by_cat: Dict[str, List[str]] = {}
    for name in tax.canonical_names:
        cat = tax.category_of(name)
        by_cat.setdefault(cat, []).append(name)
    for cat, names in by_cat.items():
        cat_cn = tax.category_names.get(cat, cat)
        catalog_lines.append(f"- {cat_cn}：{'、'.join(names)}")
    catalog = "\n".join(catalog_lines)

    system = (
        "你是严谨的招聘信息结构化抽取引擎，服务于网络工程/网络安全岗位研究。"
        "只能依据 JD 原文明确给出的信息或可由原文直接合理推断的语义进行抽取，"
        "不得编造JD中不存在的技能、证书、城市或年限。技能名称优先归一到给定标准名。"
        "只输出一个合法 JSON 对象，不要输出解释、Markdown 或代码块。"
    )
    user = f"""请从下面的招聘 JD 中抽取结构化信息，返回 JSON，结构示例（值为类型说明）：
{json.dumps(SKILL_SCHEMA_HINT, ensure_ascii=False, indent=2)}

可选标准技能名表（按类别）：
{catalog}

抽取规则：
1. skills 要覆盖技术技能、安全技能、工具、证书与明确要求的软技能；
2. 原文用别名/缩写/隐含表达（如“护网值守”对应“攻防演练”）时，归一到标准名；
3. 原文没有依据的字段留空或 null；responsibilities/requirements 各保留 3-10 条要点；
4. 确保 JSON 可被 json.loads 解析，字符串中不要出现未转义换行。

招聘 JD 正文：
<<<
{jd_text[:max_chars]}
>>>"""
    return [{"role": "system", "content": system},
            {"role": "user", "content": user}]


def parse_json_response(content: str) -> Dict[str, Any]:
    """从模型输出中鲁棒提取 JSON（去代码块、截取最外层花括号）。"""
    if not content:
        raise ValueError("模型返回为空")
    text = content.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            candidate = text[start:end + 1]
            return json.loads(candidate)
        raise


# ------------------------------------------------------------------
# 后端实现
# ------------------------------------------------------------------

class BaseBackend:
    name = "base"
    model = "unknown"

    def available(self) -> Tuple[bool, str]:
        return True, ""

    def chat(self, messages: List[Dict[str, str]]) -> str:
        raise NotImplementedError


class OllamaBackend(BaseBackend):
    name = "ollama"

    def __init__(self, cfg: Dict[str, Any]):
        self.base_url = cfg["base_url"].rstrip("/")
        self.model = cfg["model"]
        self.timeout = cfg.get("timeout_sec", 300)
        self.options = cfg.get("options", {})

    def available(self) -> Tuple[bool, str]:
        try:
            r = requests.get(self.base_url + "/api/tags", timeout=5)
            r.raise_for_status()
            names = [m.get("name", "") for m in r.json().get("models", [])]
            if self.model in names:
                return True, ""
            return False, (f"Ollama 已运行但未找到模型 {self.model}；"
                           f"请执行 `ollama pull {self.model}`（已安装模型: {names[:8]}）")
        except Exception as e:
            return False, f"无法连接 Ollama 服务({self.base_url})：{e}。请先安装并启动 Ollama。"

    def chat(self, messages: List[Dict[str, str]]) -> str:
        resp = requests.post(
            self.base_url + "/api/chat",
            json={"model": self.model, "messages": messages, "stream": False,
                  "format": "json", "options": self.options},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"]


class OpenAICompatibleBackend(BaseBackend):
    name = "openai_compatible"

    def __init__(self, cfg: Dict[str, Any]):
        self.base_url = cfg["base_url"].rstrip("/")
        self.model = cfg["model"]
        self.api_key = os.environ.get(cfg.get("api_key_env", "OPENAI_API_KEY")) \
            or os.environ.get("OPENAI_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
        self.timeout = cfg.get("timeout_sec", 120)
        self.temperature = cfg.get("temperature", 0.1)
        self.max_tokens = cfg.get("max_tokens")
        self.json_mode = cfg.get("json_mode", True)

    def available(self) -> Tuple[bool, str]:
        if not self.api_key:
            return False, "未检测到 API Key（设置环境变量 OPENAI_API_KEY / DEEPSEEK_API_KEY）"
        return True, ""

    def chat(self, messages: List[Dict[str, str]]) -> str:
        url = self.base_url + "/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload: Dict[str, Any] = {"model": self.model, "messages": messages,
                                   "temperature": self.temperature}
        if self.max_tokens:
            payload["max_tokens"] = int(self.max_tokens)
        if self.json_mode:
            payload["response_format"] = {"type": "json_object"}
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
            if resp.status_code == 400 and self.json_mode:
                payload.pop("response_format", None)
                resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
            resp.raise_for_status()
        except requests.HTTPError as e:
            raise RuntimeError(f"兼容 API 调用失败: {e} | {getattr(e.response, 'text', '')[:300]}")
        return resp.json()["choices"][0]["message"]["content"]


class TransformersBackend(BaseBackend):
    name = "transformers"

    def __init__(self, cfg: Dict[str, Any]):
        self.cfg = cfg
        self.model = cfg.get("model_path", "Qwen/Qwen2.5-7B-Instruct")
        self._pipe = None

    def available(self) -> Tuple[bool, str]:
        try:
            import importlib.util
            if importlib.util.find_spec("transformers") is None:
                return False, "未安装 transformers"
            if importlib.util.find_spec("torch") is None:
                return False, "未安装 torch"
        except Exception as e:
            return False, str(e)
        # auto 模式下只接受已存在的本地路径，避免隐式下载数 GB 权重
        if not Path(self.model).exists():
            return False, f"transformers 后端仅在 model_path 为已下载目录时自动启用：{self.model}"
        return True, ""

    def _ensure_pipe(self):
        if self._pipe is not None:
            return
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        kw = {"device_map": self.cfg.get("device_map", "auto")}
        dtype = getattr(torch, self.cfg.get("torch_dtype", "float16"), torch.float16)
        kw["torch_dtype"] = dtype
        if self.cfg.get("load_in_4bit"):
            kw["load_in_4bit"] = True
        self.tokenizer = AutoTokenizer.from_pretrained(self.model)
        self._model = AutoModelForCausalLM.from_pretrained(self.model, **kw)

    def chat(self, messages: List[Dict[str, str]]) -> str:
        self._ensure_pipe()
        import torch
        text = self.tokenizer.apply_chat_template(messages, tokenize=False,
                                                  add_generation_prompt=True)
        inputs = self.tokenizer(text, return_tensors="pt").to(self._model.device)
        with torch.no_grad():
            out = self._model.generate(
                **inputs,
                max_new_tokens=self.cfg.get("max_new_tokens", 2048),
                temperature=self.cfg.get("temperature", 0.1),
                do_sample=self.cfg.get("temperature", 0.1) > 0,
            )
        gen = out[0][inputs["input_ids"].shape[1]:]
        return self.tokenizer.decode(gen, skip_special_tokens=True)


def resolve_backend(config: Optional[Dict[str, Any]] = None) -> Tuple[Optional[BaseBackend], str]:
    cfg = config or model_config()
    want = cfg.get("backend", "auto")
    candidates: List[BaseBackend] = []
    if want in ("auto", "ollama"):
        candidates.append(OllamaBackend(cfg["ollama"]))
    if want in ("auto", "openai_compatible"):
        candidates.append(OpenAICompatibleBackend(cfg["openai_compatible"]))
    if want in ("auto", "transformers"):
        candidates.append(TransformersBackend(cfg["transformers"]))
    if want == "none":
        return None, "配置指定 backend=none"

    reasons = []
    for backend in candidates:
        ok, reason = backend.available()
        if ok:
            logger.info("使用 LLM 后端：%s（模型 %s）", backend.name, backend.model)
            return backend, ""
        reasons.append(f"[{backend.name}] {reason}")
    return None, " ; ".join(reasons)


# ------------------------------------------------------------------
# 批量抽取
# ------------------------------------------------------------------

def run_llm_extraction(jds_csv: Path | str = PROCESSED_DIR / "jds_clean.csv",
                       out_csv: Path | str = PROCESSED_DIR / "extraction_llm.csv",
                       status_path: Path | str = PROCESSED_DIR / "llm_run.json",
                       limit: int = 0,
                       force: bool = False,
                       gold_only: bool = False,
                       config: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
    cfg = config or model_config()
    ext_cfg = cfg.get("extraction", {})
    tax = SkillTaxonomy()
    status_path = Path(status_path)

    backend, skip_reason = resolve_backend(cfg)
    if backend is None:
        status = {"status": "skipped", "reason": skip_reason,
                  "hint": "安装 Ollama 后执行 ollama pull qwen2.5:7b-instruct，再重跑本步骤；"
                          "或在 config/model.yaml 配置 OpenAI 兼容 API。"}
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.warning("LLM 抽取跳过：%s", skip_reason)
        return pd.DataFrame(columns=EXTRACTION_FIELDS)

    df = pd.read_csv(jds_csv)
    df["jd_text"] = df["jd_text"].fillna("")
    if gold_only:
        gold_path = PROCESSED_DIR / "gold_annotations.csv"
        if not gold_path.exists():
            gold_path = PROCESSED_DIR / "synthetic_gold_skills.csv"
        if not gold_path.exists():
            raise FileNotFoundError("--gold-only 需要 gold_annotations.csv 或 synthetic_gold_skills.csv")
        gold_ids = set(pd.read_csv(gold_path)["jd_id"].astype(str))
        before = len(df)
        df = df[df["jd_id"].astype(str).isin(gold_ids)].copy()
        logger.info("金标范围过滤：%d -> %d 条 JD", before, len(df))
    if limit and limit > 0:
        df = df.head(limit)

    rows: List[Dict] = []
    errors: List[Dict] = []
    n_cache = n_call = 0
    t0 = time.time()

    for pos, (idx, rec) in enumerate(df.iterrows(), start=1):
        jd_id = str(rec["jd_id"])
        cache_file = LLM_RAW_DIR / f"{jd_id}.json"
        parsed: Optional[Dict] = None

        if ext_cfg.get("use_cache", True) and cache_file.exists() and not force:
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                parsed = cached.get("parsed")
                n_cache += 1
            except Exception:
                parsed = None

        if parsed is None:
            messages = build_messages(str(rec["jd_text"]), tax,
                                      max_chars=ext_cfg.get("max_chars", 6000))
            last_err = ""
            for attempt in range(ext_cfg.get("max_retries", 2) + 1):
                try:
                    content = backend.chat(messages)
                    parsed = parse_json_response(content)
                    cache_file.write_text(json.dumps(
                        {"jd_id": jd_id, "backend": backend.name, "model": backend.model,
                         "ts": datetime.now().isoformat(timespec="seconds"),
                         "raw": content, "parsed": parsed},
                        ensure_ascii=False, indent=2), encoding="utf-8")
                    n_call += 1
                    time.sleep(ext_cfg.get("request_interval_sec", 0.5))
                    break
                except Exception as e:  # noqa: BLE001
                    last_err = str(e)
                    logger.warning("%s 第 %d 次抽取失败：%s", jd_id, attempt + 1, last_err[:200])
                    time.sleep(1.5 * (attempt + 1))
            if parsed is None:
                errors.append({"jd_id": jd_id, "error": last_err})
                continue

        for item in parsed.get("skills", []) or []:
            raw_name = item.get("name", "") if isinstance(item, dict) else str(item)
            if not raw_name:
                continue
            canonical = tax.normalize(raw_name)
            rows.append({
                "jd_id": jd_id,
                "skill_name": canonical,
                "category": tax.category_of(canonical),
                "matched_text": "",
                "start": "",
                "end": "",
                "extractor": f"{backend.name}:{backend.model}",
            })

        if pos % 20 == 0 or pos == len(df):
            logger.info("LLM 抽取进度 %d/%d（新调用 %d，缓存 %d，错误 %d）",
                        pos, len(df), n_call, n_cache, len(errors))

    write_csv(rows, out_csv, EXTRACTION_FIELDS)
    status = {
        "status": "ok",
        "backend": backend.name,
        "model": backend.model,
        "gold_only": bool(gold_only),
        "n_jds": int(len(df)),
        "n_skill_rows": len(rows),
        "n_new_calls": n_call,
        "n_cache_hits": n_cache,
        "n_errors": len(errors),
        "errors": errors[:50],
        "elapsed_sec": round(time.time() - t0, 1),
        "ts": datetime.now().isoformat(timespec="seconds"),
    }
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("LLM 抽取完成：%d 条技能行，错误 %d，用时 %.1fs",
                len(rows), len(errors), status["elapsed_sec"])
    return pd.DataFrame(rows, columns=EXTRACTION_FIELDS)
