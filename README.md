# 大模型时代网络工程 / 网络安全就业分析、岗位画像与学习路径设计

《开源人工智能》课程作业配套项目：采集公开网络工程 / 网络安全招聘 JD，完成清洗脱敏、
技能抽取（正则 Baseline + 本地开源 LLM）、标注评估（P/R/F1 与误差分析）、技能聚类统计、
目标岗位画像（OWASP LLM Top 10 / NIST 映射）与分阶段学习路径设计。

> **数据真实性声明（务必先读）**
>
> 1. 仓库当前**默认可复现的 241 条分析数据来自确定性合成器**（`source=synthetic`，公司名均带“（模拟）”）
>    与 4 条**离线虚构示例**（`data/sample_sites/`，用于演示采集适配器）。它们用于跑通流水线、
>    验证评估逻辑与课堂演示，**不是真实爬取的招聘数据，报告中不得声称为真实采集结果**。
> 2. “不少于 200 条公开真实 JD”需要按本文档[接入真实数据](#5-接入真实jd的三种合规方式)完成
>    （公开数据集导入 / 合规站点采集 / 人工导出 CSV）。代码已就绪，数据许可与下载需使用者自行完成。
> 3. 本地开源 LLM 抽取代码已完成（Ollama / OpenAI 兼容 API / transformers 三后端），
>    但当前环境未安装 Ollama，因此 `05` 步骤会如实写入 `llm_run.json(status=skipped)`，
>    **不会伪造任何 LLM 指标**。安装并运行后，`06/07` 会自动生成 LLM 对比结果。

---

## 1. 评分点与交付物映射

| 评分项 | 分值 | 对应实现 / 产物 |
|---|---:|---|
| 数据采集清洗 | 20 | `scripts/01_collect.py`（合规 HTTP、robots、限速、缓存；JSON/HTML 适配器；公开数据集导入；合成器）、`scripts/02_clean.py`（HTML/噪声清洗、6 类 PII 脱敏、薪资/经验/学历归一、精确+近似去重）；产物 `data/raw/*.jsonl`、`data/processed/jds_clean.csv`、`cleaning_report.json` |
| 开源大模型分析与评估 | 30 | `scripts/03_run_regex.py`（156 技能词典 + 正则 baseline）、`scripts/05_run_llm.py`（Qwen2.5/Llama 本地抽取、JSON 校验、断点缓存）、`scripts/04_make_annotations.py`（分层抽样 80 条标注队列、双标 Cohen's Kappa）、`scripts/06_evaluate.py`（micro P/R/F1、分类别指标、FP/FN 误差归因+证据句）、`extraction/cluster.py`（共现矩阵 + KMeans 轮廓系数选 k） |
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
│   └── skills_taxonomy.yaml    # 11 类 156 个标准技能 + 8 个岗位族规则（单一事实源）
├── data/
│   ├── raw/                    # 原始 JSONL（合成/示例/导入/采集，按来源分文件）
│   ├── sample_sites/           # 离线虚构示例 API 与招聘页（测试采集器，无需联网）
│   ├── external/               # 自行下载的公开数据集（不随仓库分发，含下载指引）
│   ├── interim/llm_raw/        # LLM 原始返回缓存（断点续跑）
│   └── processed/              # 清洗数据、金标、抽取结果、指标、统计表
├── src/cyberjobs/
│   ├── collection/             # http_client / synthetic / generic_sites / dataset_import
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

## 4. 一键复现（无需 GPU / 无需联网模型）

```powershell
python run_all.py
```

等价于依次执行：

```powershell
python scripts/01_collect.py                 # 生成 240 条合成 JD + 4 条离线示例
python scripts/02_clean.py                   # 清洗/脱敏/去重 -> jds_clean.csv
python scripts/03_run_regex.py               # 正则 baseline 技能抽取
python scripts/04_make_annotations.py --n 80  # 80 条分层标注队列 + 合成金标
python scripts/05_run_llm.py                 # auto 探测 LLM；无环境则如实 skipped
python scripts/06_evaluate.py                # P/R/F1 + 分类别 + 误差归因
python scripts/07_analyze_charts.py          # 统计汇总 + 9 张图
```

运行测试：

```powershell
python -m unittest discover -s tests -v
```

**最近一次复现结果（seed=42）**：原始 244 条 → 清洗后 241 条（近似去重 3）；
脱敏手机号/邮箱/QQ 各 75 处；正则抽取 6056 个技能命中、覆盖 100% JD；
在 237 条带模板金标的 JD（6858 个 jd-skill 标注）上 micro
**P=0.911 / R=0.793 / F1=0.848**；生成 9 张图表，16 个单元测试全部通过。
完整数字以你本地重新运行后 `data/processed/` 与 `reports/figures/stats_summary.json` 为准。

---

## 5. 接入真实 JD 的三种合规方式

### 方式 A：导入公开数据集（推荐先做，最快凑齐 200+ 真实 JD）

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

## 6. 运行本地开源大模型（30 分项的关键步骤）

**路线 A：Ollama + Qwen2.5（推荐，RTX 4060 8GB 可跑 7B Q4）**

1. 安装 Ollama for Windows：<https://ollama.com/download>（安装系统软件需你本人确认）。
2. 拉取模型（约 4.7GB）：

   ```powershell
   ollama pull qwen2.5:7b-instruct      # 显存/速度紧张可换 qwen2.5:3b-instruct
   ollama list                           # 确认服务在 http://127.0.0.1:11434
   ```

3. 运行抽取与评估（支持断点续跑，原始 JSON 缓存在 `data/interim/llm_raw/`）：

   ```powershell
   python scripts/05_run_llm.py --backend ollama
   python scripts/06_evaluate.py
   python scripts/07_analyze_charts.py
   ```

**路线 B：OpenAI 兼容 API（DeepSeek / 通义千问等，需密钥，注意 JD 数据出域）**

```powershell
$env:OPENAI_API_KEY = "你的密钥"     # 或 $env:DEEPSEEK_API_KEY
# 修改 config/model.yaml 中 openai_compatible.base_url/model
python scripts/05_run_llm.py --backend openai_compatible
```

**路线 C：本地 transformers 权重（完全离线）**

```powershell
python -m pip install torch transformers accelerate bitsandbytes
# 在 config/model.yaml 将 backend 改为 transformers，model_path 指向本地 Qwen2.5 权重目录
python scripts/05_run_llm.py --backend transformers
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
- **聚类**：技能 × JD 二值矩阵 → KMeans，在 k=4..10 中按 cosine 轮廓系数选 k，
  并输出 Top18 技能共现矩阵。
- **合规与伦理**：默认 UA 标明课程研究用途与联系方式占位；PII 清洗覆盖身份证、手机号、
  座机、邮箱、QQ、微信；联系方式均为生成器注入的虚构样本（邮箱使用保留域名 `example.com`）。

---

## 8. 托管到开源仓库（需自行安装 Git 并确认）

当前环境未安装 Git。安装 <https://git-scm.com/download/win> 后：

```powershell
cd D:\projects\cybersec-job-analysis
git init
git add .
git commit -m "课程项目：JD 采集清洗、正则+本地LLM抽取评估、岗位画像与学习路径"
# 在 GitHub / Gitee 新建空仓库后：
git remote add origin <你的仓库 URL>
git branch -M main
git push -u origin main
```

`.gitignore` 已排除虚拟环境、日志、HTTP 缓存、LLM 原始缓存、`data/external/*`（保留说明文件）、
模型权重与 `.env`。**推送前请再次确认 `data/raw`、`data/processed` 中不含真实个人信息或
禁止再分发的第三方数据集原始文件**；课程数据建议仅以脱敏后的 `jds_clean.csv` 与统计产物入仓。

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
