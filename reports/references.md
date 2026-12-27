# 参考文献与数据 / 规范来源

> 核查日期：2026-12-27。所有外部链接均为公开来源；第三方数据集与报告的著作权、许可与使用条款
> 归原发布方所有，本项目仅用于课程研究，不商用、不再分发受限原始数据。

## 一、招聘数据集与行业报告

[1] ModelScope 数据集. **mungeryang/boss_zhipin（BOSS 直聘互联网领域岗位描述 CSV，页面标注 Apache-2.0）**[DB/OL].
<https://www.modelscope.cn/datasets/mungeryang/boss_zhipin/>.
（第三方爬取并发布的招聘数据，仅可在课程研究/学术语境使用；禁止商用、禁止据此再次抓取平台。
2026-12-27 核查：该资源为**申请制下载**，需登录 ModelScope 账号、接受协议并经作者审核通过。）

[2] 阿里云天池数据集. **数据集 221302：岗位数据（jobs.csv，约 5000 条结构化岗位）**[DB/OL].
<https://tianchi.aliyun.com/dataset/221302>.
（以结构化字段为主，使用前需确认是否包含 JD 正文及其授权范围。）

[3] 工业和信息化部教育与考试中心, 安恒信息, 中国联合网络通信有限公司软件研究院, 等.
**《AI 时代网络安全产业人才发展报告（2025）》**[R/OL]. 2025 年国家网络安全宣传周发布, 2025-09-16.
报道来源（新华社《经济参考报》经济参考网）：
<http://www.jjckb.cn/20250916/c47102cbbc59413886d6a010ed0a7525/c.html>.
关键数据（转引 ISC2 与 CyberSeek）：2025 年全球网络安全人才缺口约 480 万、同比增长 19%；
截至 2024 年底中国持证在岗人员约 32 万；A 股上市安全公司人均年薪约 24 万元、高于非上市企业 50%。

[4] CyberSeek. **Cybersecurity Supply/Demand Heat Map**[EB/OL]. <https://www.cyberseek.org/>.

[5] (ISC)². **Cybersecurity Workforce Study（年度网络安全劳动力研究）**[R/OL].
<https://www.isc2.org/research>.

## 二、AI 安全与网络安全规范框架

[6] OWASP Foundation. **OWASP Top 10 for Large Language Model Applications, 2025 Edition (v2.0)**[S/OL].
<https://owasp.org/www-project-top-10-for-large-language-model-applications/>.
2025 版十项：LLM01 提示注入（Prompt Injection）、LLM02 敏感信息泄露（Sensitive Information Disclosure）、
LLM03 供应链（Supply Chain）、LLM04 数据与模型投毒（Data and Model Poisoning）、
LLM05 输出处理不当（Improper Output Handling）、LLM06 过度代理（Excessive Agency）、
LLM07 系统提示词泄露（System Prompt Leakage）、LLM08 向量与嵌入弱点（Vector and Embedding Weaknesses）、
LLM09 错误信息（Misinformation）、LLM10 无界消耗（Unbounded Consumption）。

[7] OWASP Foundation. **OWASP Top 10 — 2021（Web 应用十大安全风险）**[S/OL]. <https://owasp.org/Top10/>.

[8] NIST. **AI Risk Management Framework (AI RMF 1.0), NIST AI 100-1**[S/OL]. 2023-01.
<https://www.nist.gov/itl/ai-risk-management-framework>.

[9] NIST. **AI 600-1: Artificial Intelligence Risk Management Framework Generative Artificial Intelligence Profile**[S/OL]. 2024-07.
<https://csrc.nist.gov/pubs/ai/600/1/final>.

[10] NIST. **Cybersecurity Framework (CSF) 2.0, NIST CSWP 29**[S/OL]. 2024-02.
<https://www.nist.gov/cyberframework>.

[11] NIST. **SP 800-181 Rev.1: Workforce Framework for Cybersecurity (NICE Framework)**[S/OL]. 2020.
<https://csrc.nist.gov/pubs/sp/800/181/r1/final>.

[12] IETF. **RFC 9309: Robots Exclusion Protocol**[S/OL]. 2022-09.
<https://www.rfc-editor.org/rfc/rfc9309>.

[13] MITRE. **ATT&CK® 知识库（Enterprise Matrix）**[EB/OL]. <https://attack.mitre.org/>.

## 三、中国法律法规与标准

[14] 全国人民代表大会常务委员会. **中华人民共和国网络安全法**[Z]. 2016 年通过, 2017-06-01 施行；
现行有效文本以国家法律法规数据库为准：<https://flk.npc.gov.cn/>.

[15] 全国人民代表大会常务委员会. **中华人民共和国数据安全法**[Z]. 2021-06-10 通过, 2021-09-01 施行.
国家法律法规数据库：<https://flk.npc.gov.cn/>.

[16] 全国人民代表大会常务委员会. **中华人民共和国个人信息保护法**[Z]. 2021-08-20 通过, 2021-11-01 施行.
国家法律法规数据库：<https://flk.npc.gov.cn/>.

[17] 国家市场监督管理总局, 国家标准化管理委员会. **GB/T 22239-2019 信息安全技术 网络安全等级保护基本要求**[S].
国家标准全文公开系统：<https://openstd.samr.gov.cn/>.

## 四、开源模型与技术方法

[18] Qwen Team. **Qwen2.5 Technical Report**[R/OL]. arXiv:2412.15115, 2024.
<https://arxiv.org/abs/2412.15115>. 模型权重：<https://huggingface.co/Qwen>；
本地运行分发参考 Ollama 模型库：<https://ollama.com/library/qwen2.5>.

[19] Grattafiori A, Dubey A, Jauhri A, et al. **The Llama 3 Herd of Models**[R/OL]. arXiv:2407.21783, 2024.
<https://arxiv.org/abs/2407.21783>.

[20] Rousseeuw P J. Silhouettes: A graphical aid to the interpretation and validation of cluster analysis[J].
*Journal of Computational and Applied Mathematics*, 1987, 20: 53–65.
（轮廓系数；工程实现见 scikit-learn `silhouette_score` 文档：
<https://scikit-learn.org/stable/modules/generated/sklearn.metrics.silhouette_score.html>。）

[21] Cohen J. A Coefficient of Agreement for Nominal Scales[J].
*Educational and Psychological Measurement*, 1960, 20(1): 37–46.（Cohen's Kappa 标注一致性。）

[22] **Sigma 检测规则规范 / SigmaHQ 规则仓库**[EB/OL]. <https://github.com/SigmaHQ/sigma>.

[23] **YARA 规则语言文档（VirusTotal）**[EB/OL]. <https://yara.readthedocs.io/>.

## 五、本项目直接使用的主要开源软件

Python 3.10+；pandas、NumPy、matplotlib、scikit-learn、jieba、BeautifulSoup4/lxml、
PyYAML、requests、Ollama HTTP API / OpenAI 兼容 API / Hugging Face Transformers（可选）。
依赖版本见项目根目录 `requirements.txt`，各组件版权归原作者所有。

## 六、本项目实际采集的公开招聘来源

[24] 人力资源和社会保障部. **中国公共招聘网**[EB/OL]. <http://job.mohrss.gov.cn/>.
访问与采集日期：2026-12-27。项目仅采集公开职位列表/职位信息用于课程研究，不采集求职者信息；
当日核查 `http://job.mohrss.gov.cn/robots.txt` 返回 HTTP 200 且正文为空（无禁止抓取规则），
采集器仍采用约 3 秒/主机限速、本地缓存、失败退避与 PII 最小化/脱敏。该来源的著作权、使用条款与
后续变更归原网站所有；如网站规则或访问状态变化，应以最新 `robots.txt`、用户协议和法律法规为准并停止采集。

> 来源测试备注：`https://www.ncss.cn/student/joblist.html` 跳转学信网登录并出现验证码，项目未绕过认证或验证码，未采集；
> `https://talent.baidu.com/jobs/social-list` 为单一企业招聘 SPA，本次未作为主数据源；
> `https://www.zhipin.com/web/geek/jobs` 的 `robots.txt`（2026-12-27 核查）禁止带查询参数的检索路径，
> 项目未实现批量采集器，也未绕过登录、验证码或风控。

## 七、云端模型服务文档

[25] DeepSeek. **DeepSeek API Docs：Quick Start / JSON Output**[EB/OL]. 访问日期：2026-12-27.
<https://api-docs.deepseek.com/zh-cn/>；<https://api-docs.deepseek.com/zh-cn/guides/json_mode>.
本项目使用其 OpenAI 兼容端点与 `deepseek-flash` 模型完成 237 条合成金标 JD 的云端对比实验；
服务可用性、模型名、计费与数据条款以 DeepSeek 官方当时文档和账户控制台为准。
