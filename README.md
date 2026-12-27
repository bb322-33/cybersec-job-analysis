# 大模型时代网络工程 / 网络安全就业分析、岗位画像与学习路径设计

《开源人工智能》课程作业配套项目：采集公开网络工程 / 网络安全招聘 JD，完成清洗脱敏、
技能抽取（正则 Baseline + LLM 对比）、标注评估（P/R/F1 与误差分析）、技能聚类统计、
目标岗位画像（OWASP LLM Top 10 / NIST 映射）与分阶段学习路径设计。当前已完成
DeepSeek 云端兼容 API 在 237 条合成金标 JD 上的对比；Ollama/Qwen 本地模型仍为可选待补实验。

> **数据真实性声明（务必先读）**
>
> 1. 仓库当前采用**真实数据 + 合成金标**双口径：2026-12-27 从中国公共招聘网（人社部）合规采集原始岗位 **914 条**，经相关性审计保留 343 条，清洗去重后得到 **265 条真实相关 JD**（`source=site_mohrss`）。真实清洗结果位于 `data/processed/real/`；原始 `data/raw/mohrss.jsonl` 含未完全脱敏正文，已被 `.gitignore` 排除。另有 **237 条确定性合成 JD**（`source=synthetic`，公司名均带“（模拟）”）
>    与 4 条**离线虚构示例**（`data/sample_sites/`，用于演示采集适配器）。合成数据用于跑通流水线、
>    验证评估逻辑与课堂演示；其 P/R/F1 是模板金标结果，**不得声称为真实人工标注准确率**。
> 2. 已生成 80 条真实 JD 人工标注队列 `data/processed/annotation_queue.csv`（`mohrss_` 前缀），
>    但 `human_skills` 尚待填写；人工标注完成前不报告真实 P/R/F1/Kappa。更多数据源扩展方式见第 5 节。
> 3. LLM 抽取代码支持 Ollama / OpenAI 兼容 API / transformers 三后端。本次实际完成的是
>    **DeepSeek 云端兼容 API（`deepseek-flash`）在 237 条合成金标 JD 上的实验**：
>    P=0.9419、R=0.8771、F1=0.9083；这不是真实人工标注结果，也不是本地 Qwen/Ollama 结果。
>    本地开源模型仍可按第 6 节补跑；未配置密钥或 Ollama 时 `05` 会如实写入 skipped，不会伪造指标。

---

## 1. 评分点与交付物映射

| 评分项 | 分值 | 对应实现 / 产物 |
|---|---:|---|
| 数据采集清洗 | 20 | `scripts/01_collect.py`（合规 HTTP、robots、限速、缓存；JSON/HTML 适配器；公开数据集导入；合成器）、`scripts/02_clean.py`（HTML/噪声清洗、6 类 PII 脱敏、薪资/经验/学历归一、精确+近似去重）；产物 `data/raw/*.jsonl`、`data/processed/jds_clean.csv`、`cleaning_report.json` |
| 开源大模型分析与评估 | 30 | `scripts/03_run_regex.py`（156 技能词典 + 正则 baseline）、`scripts/05_run_llm.py`（Ollama/Qwen 本地、DeepSeek/OpenAI 兼容 API、transformers；JSON 校验、断点缓存、`--gold-only` 成本控制）、`scripts/04_make_annotations.py`（分层抽样 80 条标注队列、双标 Cohen's Kappa）、`scripts/06_evaluate.py`（micro P/R/F1、分类别指标、FP/FN 误差归因+证据句）、`extraction/cluster.py`（共现矩阵 + KMeans 轮廓系数选 k）。本次已完成 DeepSeek 云端合成金标对比，本地 Qwen 为待补项 |
| 岗位画像与任职要求 | 25 | `reports/report.md` 第 6 章：以统计结果选定 **AI 增强安全运营 / SOC 分析师** 为目标岗位，含职责、硬/能力要求、OWASP LLM Top 10(2025)、NIST CSF 2.0 / AI RMF / AI 600-1 / NICE 映射 |
| 学习路径与阶段产出 | 25 | `reports/report.md` 第 7–8 章：4 阶段路径，每阶段附周期、材料、**可验证产出**与求职作品集规划 |
| 拓展（可选） | ≤10 | 合规采集框架（RFC 9309 robots、每主机 3s 限速、退避重试、HTTP 缓存）、PII 脱敏、双标一致性、技能聚类轮廓系数、三种 LLM 后端、16 个单元测试、一键复现 |

---

## 2. 目录结构

```text
cybersec-job-analysis/
├── config/
│   ├── sources.yaml            # 采集合规参数、合成数据参数、数据集/站点/目标配置
│   ├── model.yaml              # LLM 后端与抽取参数（默认 auto 探测）
│   └── skills_taxonomy.yaml    # 11 类 156 个标准技能 + 10 个岗位族规则（单一事实源）
├── data/
│   ├── raw/                    # 原始 JSONL（合成/示例/导入/采集，按来源分文件）
│   ├── sample_sites/           # 离线虚构示例 API 与招聘页（测试采集器，无需联网）
│   ├── external/               # 自行下载的公开数据集（不随仓库分发，含下载指引）
│   ├── interim/llm_raw/        # LLM 原始返回缓存（断点续跑）
│   └── processed/              # 清洗数据、金标、抽取结果、指标、统计表（real/ 为 265 条真实子集）
├── src/cyberjobs/
│   ├── collection/             # http_client / mohrss / relevance / synthetic / generic_sites / dataset_import
│   ├── cleaning/clean.py       # 清洗、脱敏、归一化、去重、岗位族分类
│   ├── extraction/             # skills_dict / regex_baseline / llm_extractor / cluster
│   ├── evaluation/             # annotate（标注队列/Kappa）/ metrics（P/R/F1/误差）
│   ├── analysis/               # stats（统计汇总）/ charts（9 张图，中文字体）
│   └── utils/                  # 日志、JSONL/CSV IO
├── scripts/                    # 01..07 分步可复现 CLI
├── tests/                      # unittest：清洗/正则/指标/合成数据（16 个用例）
├── reports/
│   ├── report.md               # 分析报告（数字均来自 data/processed 与 reports/figures）
│   ├── references.md           # 参考文献与数据/规范来源（含 URL 与核查日期）
│   └── figures/                # 9 张 PNG + stats_summary.json
├── run_all.py                  # 一键顺序执行 01..07
└── requirements.txt
```

---

## 3. 环境安装

要求 Python 3.10+（开发与验证环境为 Windows + Python 3.14 + RTX 4060 Laptop 8GB）。

```powershell
# 1) 进入项目目录
cd D:\projects\cybersec-job-analysis

# 2) 建议创建虚拟环境（可选）
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3) 安装依赖
python -m pip install -r requirements.txt
```

> 若 PowerShell 阻止执行 `Activate.ps1`，可直接使用 `python` 运行所有脚本，无需激活；
> 或在理解风险后以当前用户范围调整执行策略。不要运行来源不明的 `.ps1` 脚本。

---

## 4. 一键复现（正则/统计无需 GPU；LLM 为可选步骤）

```powershell
python run_all.py --skip-llm
```

`run_all.py --skip-llm` 复现 03–07 的正则抽取、评估和图表；不带 `--skip-llm` 时，05 步骤默认追加
`--gold-only`，即只处理 237 条合成金标 JD（已缓存则不重复调用），避免对 265 条暂无金标的真实 JD 产生费用。
若本地存在 `data/raw/mohrss.jsonl`，运行过程中会重跑清洗。
由于未脱敏原始 `mohrss.jsonl` 不随 Git 分发，新克隆环境缺少该文件时，脚本会**跳过 `02_clean.py`**，
避免用仅合成/示例数据覆盖仓库已提交的 265 条真实脱敏产物。若要完整复现 raw → clean，先执行
`python scripts/01_collect.py --source mohrss`，再运行 `python run_all.py`；确认要丢弃真实清洗子集时，
可显式使用 `python run_all.py --rebuild-clean`。

等价的分步命令为：

```powershell
python scripts/01_collect.py --source synthetic --n 240 --seed 42  # 240 条合成 JD
python scripts/01_collect.py --source demo-fixture                # 4 条离线示例
python scripts/02_clean.py                   # 清洗/脱敏/去重 -> 全量与 real/ 子集
python scripts/03_run_regex.py               # 正则 baseline 技能抽取
python scripts/04_make_annotations.py --n 80 --corpus real        # 80 条真实 JD 标注队列
python scripts/05_run_llm.py --backend openai_compatible --gold-only  # 本次云端实验；无 Key 可跳过
python scripts/06_evaluate.py                # 合成金标 P/R/F1 + 分类别 + 误差归因
python scripts/07_analyze_charts.py          # all 9 张 + real 7 张图与两套统计（描述统计固定用正则表）
```

运行测试：

```powershell
python -m unittest discover -s tests -v
```

**最近一次复现结果（2026-12-27）**：全量原始 1158 条（人社部 914 + 合成 240 + 示例 4）→
清洗后 **506 条**（真实 265 + 合成 237 + 示例 4），精确去重 77、近似去重 4；
脱敏手机号 225、邮箱 89、QQ 75、座机 23。正则在全量语料产生 6716 条技能命中；
在 265 条真实 JD 上覆盖 200 条（75.5%）、660 条命中。合成金标 237 条 JD、6858 个 jd-skill 标注上：

- 正则 Baseline：micro **P=0.9111 / R=0.7931 / F1=0.8480**；
- DeepSeek `deepseek-flash` 云端 LLM：micro **P=0.9419 / R=0.8771 / F1=0.9083**，237 条、0 错误、1555.7 秒；
- 上述 LLM 指标是模板弱金标结果，**不是真实人工标注准确率**；本地 Qwen/Ollama 结果待补。

已生成全量 9 张与真实 7 张图表，16 个单元测试全部通过。完整数字以本地重新运行后的
`data/processed/cleaning_report.json`、`data/processed/metrics.json`、`llm_run.json`、
`data/processed/real/stats_summary.json` 为准。

---

## 5. 真实 JD 数据源与扩展方式

### 已实现：中国公共招聘网（人社部）合规采集

项目已内置 `collection/mohrss.py` 与独立相关性审计器 `collection/relevance.py`。2026-12-27 核实：

- 入口：`http://job.mohrss.gov.cn`（当前环境 `https` 连接超时，使用可访问的 `http`）；
- `/robots.txt` 返回 HTTP 200 且正文为空，即无禁止抓取规则；采集器仍保持每主机约 3 秒限速、缓存和退避；
- 不登录、不绕过验证码；不采集求职者信息；职位记录中的联系人、电话、详细地址字段刻意不写入；
- 采集结果：原始 914 条 → 相关性通过 343 条 → 清洗去重后 265 条真实相关 JD。

```powershell
$env:PYTHONIOENCODING='utf-8'
python scripts/01_collect.py --source mohrss
python scripts/02_clean.py
python scripts/03_run_regex.py
python scripts/04_make_annotations.py --n 80 --corpus real
python scripts/07_analyze_charts.py
```

审计表为 `data/processed/mohrss_relevance_audit.csv`，真实语料产物在 `data/processed/real/` 与
`reports/figures/real/`。`data/raw/mohrss.jsonl` 可能包含 JD 正文中的未脱敏联系方式，因此被 `.gitignore` 排除；
Git 只发布清洗脱敏后的 processed 产物与公开岗位审计信息。

用户提供的其他入口处置如下：`ncss.cn` 跳转学信网登录并带验证码，不绕过，已放弃；
`talent.baidu.com` 是单一企业 SPA 且安全岗位少，保留为备选源，未纳入本次主样本；
`zhipin.com` 的 `/robots.txt` 禁止 `query/key/city/page` 等带参检索路径及宽泛的 `/*?*`，
因此不实现 BOSS 直聘批量爬虫，也不绕过登录、验证码、风控或签名接口。若手动整理少量 JD，
请先确认平台条款，原始 CSV 仅放本地 `data/external/`，不要提交未脱敏原始数据。

### 方式 A：导入公开数据集（扩展跨平台样本）

1. 阅读 [`data/external/README.md`](data/external/README.md)，手动下载，例如：
   - ModelScope `mungeryang/boss_zhipin`（BOSS 直聘互联网岗位描述 CSV，Apache-2.0，第三方发布，
     **仅课程研究、勿商用、勿再抓取**；注意该数据集为**申请制**，需登录并经作者审核）：
     <https://www.modelscope.cn/datasets/mungeryang/boss_zhipin/>
   - 阿里云天池数据集 221302《岗位数据》（约 5000 条结构化岗位，注意可能无 JD 正文）：
     <https://tianchi.aliyun.com/dataset/221302>
2. 把 CSV/Excel 放到 `data/external/`，在 `config/sources.yaml` 的 `external_datasets`
   中把对应项 `enabled` 改为 `true`，按真实表头核对 `column_map`（不填则按候选列名自动识别）。
3. 运行：

   ```powershell
   python scripts/01_collect.py --source external
   python scripts/02_clean.py
   python scripts/03_run_regex.py
   python scripts/04_make_annotations.py --n 80
   python scripts/06_evaluate.py
   python scripts/07_analyze_charts.py
   ```

4. 真实数据没有合成金标：请在 `data/processed/annotation_queue.csv` 的 `human_skills`
   列人工标注，另存为 `annotations_human_a.csv`（长表 `jd_id,skill_name`），
   两人独立标注后用 `--human-a/--human-b` 计算 Kappa，并用 `--gold-human` 指定最终金标。

### 方式 B：采集明确允许采集的公开招聘页 / JSON 接口

- 在 `config/sources.yaml` 的 `targets` 中按 `json_api` 或 `html_list` 模板配置
  （列表页 + 详情页 CSS 选择器 / JSON 字段路径），默认全部 `enabled: false`。
- 采集器强制：读取并遵守 `robots.txt`（RFC 9309）、自定义真实 UA（请把联系邮箱改成你自己的）、
  **每主机 ≥3 秒限速**、指数退避重试、仅缓存不绕过登录/验证码/反爬。
- **采集前必须人工核查目标网站的 robots.txt、用户协议与版权声明**；课程研究也应控制规模、
  不采集个人求职者信息、不影响目标站点运行。

```powershell
python scripts/01_collect.py --source targets
```

### 方式 C：人工 / 其他合规渠道导出 CSV

按 `data/processed/jds_clean.csv` 的字段整理（最少需要 `title` 与 `jd_text`），
保存为 UTF-8 CSV 放入 `data/external/`，复用方式 A 的导入器并显式配置 `column_map`。

---

## 6. 运行 LLM 抽取与对比（云端已完成；本地开源模型可选补跑）

### 本次已完成：DeepSeek 云端兼容 API

在项目根目录创建 `.env`（已被 `.gitignore` 忽略），写入：

```env
DEEPSEEK_API_KEY=sk-你的密钥
```

当前 `config/model.yaml` 按 DeepSeek 2026-12-27 文档配置为
`https://api.deepseek.com` + `deepseek-flash`。建议先用 `--gold-only --limit 1` 测试，再全量跑 237 条：

```powershell
$env:PYTHONIOENCODING='utf-8'
python scripts/05_run_llm.py --backend openai_compatible --gold-only --limit 1
python scripts/05_run_llm.py --backend openai_compatible --gold-only
python scripts/06_evaluate.py
python scripts/07_analyze_charts.py
```

本次结果：237 条 JD、6393 行原始技能输出（去重后 6386 个 jd-skill 对）、229 次新调用 + 8 缓存、
0 错误、1555.7 秒；P/R/F1 为 **0.9419 / 0.8771 / 0.9083**。原始缓存位于
`data/interim/llm_raw/`（该目录已被 Git 忽略），汇总结果在 `data/processed/extraction_llm.csv`。
云端结果必须标注为“云端 LLM + 合成弱金标”，不能写成本地 Qwen 或真实市场准确率。

### 可选：本地开源模型

**路线 A：Ollama + Qwen2.5（推荐，RTX 4060 8GB 可跑 7B Q4）**

1. 安装 Ollama for Windows：<https://ollama.com/download>（安装系统软件需你本人确认）。
2. 拉取模型（约 4.7GB）：

   ```powershell
   ollama pull qwen2.5:7b-instruct      # 显存/速度紧张可换 qwen2.5:3b-instruct
   ollama list                           # 确认服务在 http://127.0.0.1:11434
   ```

3. 运行抽取与评估（支持断点续跑，原始 JSON 缓存在 `data/interim/llm_raw/`）：

   ```powershell
   python scripts/05_run_llm.py --backend ollama --gold-only
   python scripts/06_evaluate.py
   python scripts/07_analyze_charts.py
   ```

**路线 B：其他 OpenAI 兼容 API（通义千问等，需密钥，注意 JD 数据出域）**

在 `.env` 中设置 `OPENAI_API_KEY`、`OPENAI_BASE_URL`、`OPENAI_MODEL`，或修改
`config/model.yaml` 中 `openai_compatible.base_url/model`，然后运行：

```powershell
python scripts/05_run_llm.py --backend openai_compatible --gold-only
```

**路线 C：本地 transformers 权重（完全离线）**

```powershell
python -m pip install torch transformers accelerate bitsandbytes
# 在 config/model.yaml 将 backend 改为 transformers，model_path 指向本地 Qwen2.5 权重目录
python scripts/05_run_llm.py --backend transformers --gold-only
```

抽取 Prompt 把 156 个标准技能按类别注入并约束只输出 JSON（见
`src/cyberjobs/extraction/llm_extractor.py` 的 `build_messages`）；LLM 输出经
`SkillTaxonomy.normalize()` 归一到同一套 canonical 技能后再评估，保证两条路线口径一致。

---

## 7. 主要设计与方法说明

- **单一技能事实源**：`config/skills_taxonomy.yaml` 同时驱动正则 baseline、LLM 候选词表、
  名称归一与评估类别，避免“抽取一套词、评估另一套词”。
- **评估口径**：评估单元为 `(jd_id, canonical skill)` 集合，micro P/R/F1；
  合成金标是**模板弱金标**（生成器把语义相关技能挂到 bullet，部分技能无字面表面形式），
  因此误差表中 `gold_no_surface_or_normalization_gap` 占比高，这一局限在报告第 5 章有专门讨论，
  **不能替代人工标注集**。
- **误差归因**：FN 细分为隐性语义缺口 / 显性漏抽 / 金标无表面形式；FP 细分为边界歧义、
  归一化分歧、无依据幻觉；每条误差附文本证据上下文（见 `error_analysis_*.csv` 的 `context` 列）。
- **聚类**：技能 × JD 二值矩阵 → 层次/KMeans 聚类，在 k=4..10 中按 cosine 轮廓系数选 k，
  并输出 Top18 技能共现矩阵；全量语料 silhouette=0.401，真实稀疏语料 silhouette=-0.058，报告将后者仅作探索性结果。
- **合规与伦理**：默认 UA 标明课程研究用途；PII 清洗覆盖身份证、手机号、座机、邮箱、QQ、微信；
  合成数据联系方式使用保留域名 `example.com`，真实数据中的联系方式在清洗阶段脱敏且 raw 文件不入库 Git。

---

## 8. Git 本地版本管理与可选远程托管

当前 Windows 环境已安装 Git for Windows，仓库位于 `D:\projects\cybersec-job-analysis`，主分支为 `main`，
并已完成本地提交。若新终端提示找不到 `git`，可使用完整路径：

```powershell
& "$env:LOCALAPPDATA\Programs\Git\cmd\git.exe" status --short
& "$env:LOCALAPPDATA\Programs\Git\cmd\git.exe" add -A
& "$env:LOCALAPPDATA\Programs\Git\cmd\git.exe" commit -m "更新真实人社部数据口径与报告"
```

若需要推送到 GitHub/Gitee，必须由使用者本人确认远程仓库与许可后再执行；本项目当前**只授权本地提交，未配置 remote、未推送**：

```powershell
git remote add origin <你的仓库 URL>
git branch -M main
git push -u origin main
```

`.gitignore` 已排除虚拟环境、日志、HTTP 缓存、LLM 原始缓存、`data/raw/*`（保留 `.gitkeep`）、
`data/external/*`（保留说明文件）、模型权重与 `.env`。**推送前请再次确认不提交 `data/raw/mohrss.jsonl`
等含未脱敏正文的原始文件，也不提交禁止再分发的第三方数据集原始文件**；课程仓库发布清洗脱敏后的
`data/processed` 与统计产物即可。

---

## 9. 常见问题

| 现象 | 处理 |
|---|---|
| `05` 提示无法连接 Ollama | 确认 Ollama 已安装启动、`ollama list` 正常；未安装时该步骤 skipped 属正常，不影响 01–04、06（仅正则）、07 |
| 图表中文乱码/方块 | `charts.py` 会自动选择 Microsoft YaHei / SimHei / Noto Sans CJK；Linux 需安装 `fonts-noto-cjk` 后清除 matplotlib 字体缓存 |
| 天池 CSV 读入但没有技能 | 该数据集可能只有结构化字段无 JD 正文；技能抽取需换用含岗位描述的数据集（如 ModelScope `boss_zhipin`） |
| 真实数据列名识别错误 | 在 `sources.yaml` 的 `column_map` 显式映射 `jd_text/title/...`，重跑 01、02 |
| PowerShell 提示 `npm.ps1`/脚本被禁止 | 与本项目无关；优先直接调用 `python`，或使用 `.cmd` 版本命令 |

---

## 10. 免责声明

本项目仅用于《开源人工智能》课程学习与学术研究，禁止商用；第三方数据的著作权、许可与使用条款
归原始来源所有。项目不提供任何绕过登录、验证码、反爬虫或未经授权采集的能力。报告中的岗位与
学习建议基于课程样本统计与公开规范文件，不构成职业承诺。
