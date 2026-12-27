"""确定性合成 JD 生成器（明确标注 source=synthetic / is_synthetic=True）。

用途：
1. 在尚未拿到真实 200 条 JD 前，保证整条流水线可运行、可测试、可课堂演示；
2. 为评估代码提供“生成器已知金标”（gold_skills / gold_fields），可验证评估逻辑；
3. 生成的 JD 在结构、措辞、噪声（HTML、联系方式、全角字符）上模拟真实抓取结果。

严禁：把本模块产出的数据声称为真实爬取数据。所有记录均带 synthetic 标记，
公司名均为虚构；报告中必须显式说明其“合成数据”性质与局限。
"""
from __future__ import annotations

import random
from datetime import date
from typing import Dict, List, Tuple

from ..config import taxonomy_config
from ..utils.logging import get_logger

logger = get_logger(__name__)

SkillList = List[str]
Bullet = Tuple[str, SkillList]

CITIES: List[Tuple[str, int]] = [
    ("北京", 12), ("上海", 12), ("深圳", 12), ("广州", 8), ("杭州", 9),
    ("成都", 6), ("南京", 5), ("武汉", 5), ("西安", 5), ("重庆", 4),
    ("苏州", 4), ("合肥", 3), ("长沙", 3), ("济南", 2), ("厦门", 2), ("郑州", 2),
]

COMPANY_PREFIX = ["云澜", "星衡", "启安", "数穹", "磐盾", "知微", "瀚海", "棱镜",
                  "玄甲", "清芷", "辰玑", "沐光", "屹安", "澜舟", "枢云"]
COMPANY_SUFFIX = ["科技有限公司", "信息技术有限公司", "网络安全有限公司",
                  "数字技术有限公司", "智能科技股份有限公司"]

LEVELS = ["初级", "中级", "高级", "资深/专家"]
# 各层级月薪区间（K），与经验/学历分布对应
LEVEL_SALARY = [(7, 12), (12, 20), (20, 32), (30, 50)]
LEVEL_EXP = [
    ["应届毕业生", "1年以内", "1-3年"],
    ["1-3年", "3-5年"],
    ["3-5年", "5-10年"],
    ["5-10年", "10年以上"],
]
LEVEL_EDU = [
    ["大专", "本科", "本科"],
    ["本科", "本科", "硕士"],
    ["本科", "本科", "硕士"],
    ["本科", "硕士", "硕士"],
]

# 每个岗位族：标题、权重、职责 bullets、要求 bullets、隐性语义 bullets、证书池
ROLE_PROFILES: Dict[str, Dict] = {
    "network": {
        "name": "网络工程/数通",
        "weight": 14,
        "titles": ["网络工程师", "高级网络工程师", "网络运维工程师", "数通工程师", "园区网络工程师"],
        "resp": [
            ("负责园区网与数据中心网络（路由器、交换机、防火墙、无线 AC/AP）的日常运维、监控与故障处理", ["路由与交换", "防火墙技术", "无线网络"]),
            ("参与网络架构优化，完成 VLAN 划分、OSPF/BGP 路由策略、NAT 与 VPN 接入配置", ["VLAN", "OSPF", "BGP", "NAT", "VPN"]),
            ("使用 Zabbix/Prometheus/Grafana 建设设备与链路监控告警体系", ["Zabbix", "Prometheus", "Grafana"]),
            ("维护 DHCP、DNS、负载均衡等基础网络服务，处理域名解析与流量调度问题", ["DHCP", "DNS", "负载均衡"]),
            ("编写 Shell/Python 巡检脚本与 Ansible 自动化作业，提升网络交付与巡检效率", ["Shell脚本", "Python", "Ansible", "自动化运维"]),
            ("配合安全团队划分安全域、梳理访问控制策略并完成防火墙策略变更", ["安全域划分", "防火墙技术", "身份与访问管理"]),
            ("负责网络设备配置备份、固件升级与网络应急预案演练，保障重大活动期间网络稳定", ["应急响应", "抗压能力"]),
            ("参与 VMware vSphere 虚拟化资源池与存储网络的规划、部署与扩容", ["VMware虚拟化"]),
        ],
        "req": [
            ("计算机、通信、网络工程等相关专业大专及以上学历", []),
            ("扎实掌握 TCP/IP 协议栈，深入理解路由交换、STP/链路聚合等原理", ["TCP/IP协议栈", "路由与交换"]),
            ("熟悉华为/H3C/思科等主流厂商设备配置，持有 CCNA/CCNP 或软考网络工程师证书者优先", ["CCNA", "CCNP", "软考信息安全工程师"]),
            ("熟悉 Linux 与 Windows Server 系统管理，能够编写 Shell/PowerShell 脚本", ["Linux", "Windows Server", "Shell脚本", "PowerShell"]),
            ("了解防火墙、IDS/IPS、VPN 等安全设备的基本配置与策略排查", ["防火墙技术", "IDS/IPS", "VPN"]),
            ("具备规范的文档撰写习惯、良好的沟通表达能力与团队协作意识", ["文档撰写", "沟通表达", "团队协作"]),
            ("责任心强，能接受值班与重大活动保障", ["责任心", "抗压能力"]),
        ],
        "implicit": [
            ("对跨省专线抖动、丢包等疑难问题进行抓包分析并推动运营商闭环", ["TCP/IP协议栈", "HTTP/HTTPS"]),
            ("主导办公网从传统架构向零信任接入与 SD-WAN 分支互联演进", ["零信任架构", "SD-WAN"]),
        ],
        "certs": ["CCNA", "CCNP", "软考信息安全工程师", "HCIA-Security"],
    },

    "soc": {
        "name": "安全运营/SOC",
        "weight": 18,
        "titles": ["安全运营工程师", "SOC分析师", "安全分析师", "安全运维工程师", "监控应急工程师"],
        "resp": [
            ("负责安全运营中心 7×24 小时告警监控、分析与研判，输出明确的告警结论", ["安全运营", "告警研判"]),
            ("对确认的安全事件执行遏制、根除、恢复与复盘，编写应急响应报告", ["安全事件处置", "应急响应", "文档撰写"]),
            ("运营防火墙、WAF、IDS/IPS、EDR、SIEM/态势感知等安全设备与平台", ["安全设备运营", "IDS/IPS", "EDR", "SIEM", "态势感知"]),
            ("结合威胁情报开展 IOC 匹配、告警降噪与主动威胁狩猎", ["威胁情报", "威胁狩猎"]),
            ("编写并维护 Sigma/YARA 检测规则，基于 MITRE ATT&CK 沉淀检测用例与攻击场景", ["Sigma规则", "YARA规则", "MITRE ATT&CK"]),
            ("使用 SOAR 编排钓鱼邮件处置、封禁、主机隔离等常见剧本", ["SOAR", "自动化运维"]),
            ("定期输出安全运营周报月报，跟踪漏洞修复、安全基线核查与整改闭环", ["漏洞管理", "安全基线核查", "文档撰写"]),
            ("参与护网行动与重保期间的监测值守、蓝队防御与攻击溯源", ["攻防演练", "蓝队防御"]),
            ("探索利用大语言模型对告警日志自动摘要、分诊与处置预案检索，建设 AI 辅助运营能力", ["大语言模型", "Prompt工程", "RAG检索增强"]),
        ],
        "req": [
            ("网络安全、计算机等相关专业本科及以上学历", []),
            ("熟悉常见 Web 攻击与主机攻击原理，理解 SQL注入、XSS、CSRF、SSRF 等漏洞成因与检测方法", ["Web安全", "SQL注入", "XSS", "CSRF", "SSRF"]),
            ("熟悉 TCP/IP、HTTP/HTTPS、DNS 等协议，能结合抓包与日志定位异常流量", ["TCP/IP协议栈", "HTTP/HTTPS", "DNS", "日志分析"]),
            ("熟练使用 Linux 常用命令分析系统/应用日志，掌握 Python 或 Shell 脚本", ["Linux", "Python", "Shell脚本"]),
            ("了解 MITRE ATT&CK 攻击链与内网横向移动常见手法", ["MITRE ATT&CK", "内网渗透"]),
            ("了解等保2.0关于日志留存、安全审计与集中管控的要求", ["等级保护2.0", "安全审计"]),
            ("持有 CISP、CISP-IRE、Security+、HCIP-Security 等证书者优先", ["CISP", "CISP-IRE", "Security+", "HCIP-Security"]),
            ("学习能力强，具备良好的抗压能力、团队协作与沟通表达能力", ["学习能力", "抗压能力", "团队协作", "沟通表达"]),
        ],
        "implicit": [
            ("从海量告警与终端日志中还原完整攻击链，输出高质量事件复盘报告", ["告警研判", "安全事件处置", "MITRE ATT&CK", "文档撰写"]),
            ("在重保期间对真实攻击行为进行持续追踪、溯源与反制", ["攻防演练", "应急响应", "威胁情报"]),
            ("构建检索增强的安全知识库，让值班分析师用自然语言快速查询处置预案", ["RAG检索增强", "安全运营", "Prompt工程"]),
            ("用大模型对告警做自动摘要与误报解释，并设计评测集评估幻觉与漏判", ["大语言模型", "Prompt工程", "告警研判"]),
        ],
        "certs": ["CISP", "CISP-IRE", "Security+", "HCIP-Security", "CISA"],
    },

    "pentest": {
        "name": "渗透测试/攻防",
        "weight": 15,
        "titles": ["渗透测试工程师", "高级渗透测试工程师", "Web安全工程师", "攻防工程师", "安全服务工程师"],
        "resp": [
            ("对 Web 应用、主机、内网与移动应用开展渗透测试，输出漏洞报告与可落地修复建议", ["渗透测试", "Web安全", "文档撰写"]),
            ("复现最新 CVE 漏洞，编写 PoC/EXP 并推动检测规则落地", ["CVE漏洞复现", "漏洞利用开发"]),
            ("熟练使用 Burp Suite、Nmap、Metasploit、Cobalt Strike 等工具开展安全评估", ["Burp Suite", "Nmap", "Metasploit", "Cobalt Strike"]),
            ("开展内网渗透、权限提升、票据攻击与横向移动评估，验证域环境整体风险", ["内网渗透", "权限提升"]),
            ("参与代码审计与漏洞扫描，推动研发修复 SQL注入、任意文件上传、反序列化等问题", ["代码审计", "漏洞扫描", "SQL注入", "文件上传漏洞", "反序列化漏洞"]),
            ("参与红队评估、攻防演练与钓鱼演练，设计贴近实战的攻击路径", ["红队评估", "攻防演练"]),
            ("跟踪国内外漏洞与攻防前沿，进行技术研究、工具开发与内部分享", ["学习能力", "Python安全开发"]),
        ],
        "req": [
            ("信息安全、计算机等相关专业本科及以上学历", []),
            ("精通 OWASP Top 10 常见漏洞的原理、利用方式与修复方案", ["OWASP Top 10", "Web安全", "SQL注入", "XSS"]),
            ("熟练使用 Burp Suite、Metasploit、Nmap、Sqlmap 等主流测试工具", ["Burp Suite", "Metasploit", "Nmap"]),
            ("掌握 Python/Java/Go 至少一门语言，能够编写安全工具与 PoC", ["Python", "Java", "Go", "Python安全开发"]),
            ("熟悉 Kali Linux 环境与标准渗透测试流程，具备独立项目交付能力", ["Kali Linux", "渗透测试"]),
            ("持有 OSCP、CISP-PTE 证书，或有 SRC 排名、CVE 编号、CTF 获奖经历者优先", ["OSCP", "CISP-PTE", "CVE漏洞复现"]),
            ("报告撰写与沟通能力良好，恪守授权测试边界与职业道德", ["文档撰写", "沟通表达", "责任心"]),
        ],
        "implicit": [
            ("在书面授权范围内对客户核心业务系统登录、支付等关键链路进行安全性验证", ["渗透测试", "Web安全"]),
            ("拿到普通员工权限后通过配置缺陷与服务漏洞逐步获取域控并给出加固方案", ["内网渗透", "权限提升"]),
        ],
        "certs": ["OSCP", "CISP-PTE", "CEH", "CISP"],
    },

    "devsecops": {
        "name": "安全开发/DevSecOps",
        "weight": 12,
        "titles": ["安全开发工程师", "DevSecOps工程师", "安全研发工程师", "应用安全工程师"],
        "resp": [
            ("将安全能力嵌入 CI/CD 流水线，落地 SAST、DAST、SCA 与容器镜像扫描", ["DevSecOps", "SAST", "DAST", "Docker"]),
            ("自研漏洞管理、安全基线核查与告警自动化平台及工具链", ["Python", "Java", "Go", "漏洞管理"]),
            ("参与安全架构评审、代码审计与开源组件治理，推动安全左移", ["代码审计", "Git"]),
            ("负责容器与 Kubernetes 安全策略即代码、准入控制与运行时防护", ["Kubernetes安全", "容器安全"]),
            ("建设漏洞全生命周期管理流程，联动研发推动修复闭环与度量", ["漏洞管理", "数据分析"]),
            ("引入大模型进行代码安全审计、漏洞修复建议生成，并系统评估误报与漏报", ["大语言模型", "Prompt工程", "代码审计"]),
        ],
        "req": [
            ("本科及以上学历，计算机、软件工程、信息安全相关专业", []),
            ("编程基础扎实，精通 Python/Java/Go 中至少一门语言", ["Python", "Java", "Go"]),
            ("熟悉 DevOps 工具链：Git、GitLab CI/Jenkins、Docker、Kubernetes", ["Git", "Docker", "Kubernetes", "自动化运维"]),
            ("熟悉 SAST/DAST 主流工具与 Web 常见漏洞原理", ["SAST", "DAST", "Web安全"]),
            ("了解网络安全基础与等保 2.0 合规要求", ["网络安全基础", "等级保护2.0"]),
            ("有 RAG、AI Agent、LangChain 实际项目经验者优先", ["RAG检索增强", "AI智能体", "LangChain"]),
            ("具备良好的团队协作、文档撰写与跨团队推动能力", ["团队协作", "文档撰写", "沟通表达"]),
        ],
        "implicit": [
            ("把安全扫描做成代码合并的强制门禁，并按仓库/团队输出漏洞趋势看板", ["DevSecOps", "SAST", "数据分析"]),
            ("设计带权限隔离与审计的智能审计助手，防止模型输出不可信修复代码直接上线", ["大语言模型", "AI智能体", "安全审计"]),
        ],
        "certs": ["CISP", "Security+", "CISSP"],
    },

    "compliance": {
        "name": "等保合规/治理",
        "weight": 12,
        "titles": ["等保测评工程师", "安全合规顾问", "信息安全工程师(合规方向)", "数据安全治理顾问"],
        "resp": [
            ("开展等保 2.0 定级备案、差距分析、测评配合与安全整改落地", ["等级保护2.0", "等保测评", "差距分析", "安全整改"]),
            ("建立并维护 ISO27001 信息安全管理体系，组织内部审核与管理评审", ["ISO27001", "安全审计"]),
            ("跟踪数据安全法、个人信息保护法及行业监管要求，开展数据分类分级与合规评估", ["数据安全法", "个人信息保护法", "数据分类分级", "隐私合规"]),
            ("编写安全管理制度、应急预案与合规报告，组织全员安全意识培训", ["文档撰写", "应急响应"]),
            ("组织风险评估、安全基线核查、供应商安全评估与整改复验", ["风险评估", "安全基线核查"]),
            ("对接测评机构与监管检查，统筹关键信息基础设施保护相关工作", ["关键信息基础设施保护"]),
        ],
        "req": [
            ("本科及以上学历，信息安全、法学、信息管理等相关专业", []),
            ("熟悉网络安全法、数据安全法、个人信息保护法与等保 2.0 标准体系", ["数据安全法", "个人信息保护法", "等级保护2.0"]),
            ("了解 NIST CSF、ISO27001 等主流安全管理框架", ["NIST CSF", "ISO27001"]),
            ("文档撰写、沟通协调与汇报能力强，能独立对接客户与监管机构", ["文档撰写", "沟通表达"]),
            ("持有 CISP、CISA、CCSK 或等保测评师相关证书者优先", ["CISP", "CISA", "CCSK"]),
            ("工作严谨细致、责任心强，能适应短期出差", ["责任心", "抗压能力"]),
        ],
        "implicit": [
            ("对照最新监管要求梳理数据处理活动清单，推动个人信息保护影响评估落地", ["个人信息保护法", "数据分类分级", "隐私合规"]),
            ("以测评为契机推动客户完成边界收敛、日志集中与运维审计建设", ["等保测评", "安全审计", "安全整改"]),
        ],
        "certs": ["CISP", "CISA", "CCSK"],
    },

    "cloudsec": {
        "name": "云安全",
        "weight": 9,
        "titles": ["云安全工程师", "云平台安全工程师", "容器安全工程师", "云原生安全工程师"],
        "resp": [
            ("负责阿里云/华为云/AWS 等云平台安全架构设计、安全基线运营与最佳实践落地", ["阿里云", "华为云", "AWS", "云安全配置管理"]),
            ("建设 CSPM/CNAPP 能力，持续检查 IAM 策略、安全组、对象存储与审计日志配置", ["云身份权限治理", "安全组与网络ACL", "云安全配置管理"]),
            ("负责容器与 Kubernetes 安全：镜像扫描、准入控制、编排配置加固与运行时检测", ["容器安全", "Kubernetes安全", "EDR"]),
            ("运营云原生安全平台 CWPP，并与 SIEM/SOAR 联动实现告警自动处置", ["云原生安全平台", "SIEM", "SOAR"]),
            ("参与云上攻防演练、云安全应急响应与事件溯源", ["攻防演练", "应急响应"]),
        ],
        "req": [
            ("本科及以上学历，3 年以上云计算、运维或安全相关经验", []),
            ("熟悉 TCP/IP 与 Linux 系统，深入理解云计算基础与主流云产品", ["TCP/IP协议栈", "Linux", "云计算基础"]),
            ("深入理解 IAM、VPC、安全组、KMS 等云安全机制与责任共担模型", ["身份与访问管理", "安全组与网络ACL", "密码学应用"]),
            ("熟悉 Docker/Kubernetes 架构及其常见攻击面与加固方法", ["Docker", "Kubernetes", "Kubernetes安全", "容器安全"]),
            ("具备 Python/Terraform 自动化能力，能够落地合规检查即代码", ["Python", "自动化运维"]),
            ("持有 CCSK、HCIP-Security、HCIE-Security 或云厂商安全专项认证者优先", ["CCSK", "HCIP-Security", "HCIE-Security"]),
        ],
        "implicit": [
            ("对全网云账号的过度授权、公开存储桶与高危端口进行持续治理", ["云身份权限治理", "云安全配置管理", "安全组与网络ACL"]),
            ("在容器集群上线前建立镜像漏洞门禁与 Pod 安全标准", ["容器安全", "Kubernetes安全"]),
        ],
        "certs": ["CCSK", "HCIP-Security", "HCIE-Security"],
    },

    "security_research": {
        "name": "安全研究/二进制",
        "weight": 8,
        "titles": ["二进制安全研究员", "逆向分析工程师", "恶意代码分析工程师", "漏洞研究员"],
        "resp": [
            ("在隔离环境中对恶意软件样本进行逆向与动态行为分析，输出分析报告和 YARA 检测规则", ["逆向工程", "恶意样本分析", "IDA Pro", "YARA规则"]),
            ("开展二进制漏洞挖掘、Fuzzing 与漏洞利用研究", ["二进制漏洞挖掘", "Fuzzing", "漏洞利用开发"]),
            ("熟练使用 IDA Pro、Ghidra、x64dbg 等工具完成脱壳、反混淆与算法还原", ["IDA Pro", "Ghidra", "x64dbg", "脱壳分析"]),
            ("分析栈溢出、堆溢出、UAF 等内存破坏漏洞并编写稳定利用代码", ["C/C++", "汇编语言", "漏洞利用开发"]),
            ("跟踪 APT 活动与最新漏洞披露，产出威胁情报与检测方案", ["威胁情报", "恶意代码分析"]),
            ("参与 EDR、沙箱等安全产品的客户端检测能力建设", ["EDR", "恶意代码分析"]),
        ],
        "req": [
            ("网络安全、计算机相关专业本科及以上学历，硕士优先", []),
            ("精通 C/C++ 语言与 x86/ARM 汇编", ["C/C++", "汇编语言"]),
            ("熟练使用 IDA Pro/Ghidra/x64dbg/OllyDbg 等逆向调试工具", ["IDA Pro", "Ghidra", "x64dbg"]),
            ("熟悉 Windows/Linux 系统底层机制、文件格式与常见漏洞利用技术", ["二进制漏洞挖掘", "漏洞利用开发"]),
            ("有 CVE 编号、CTF 获奖、漏洞赏金或知名安全会议议题者优先", ["CVE漏洞复现"]),
            ("对底层技术有强烈热情，学习能力强，能够承受深度研究工作的压力", ["学习能力", "抗压能力", "责任心"]),
        ],
        "implicit": [
            ("还原加壳木马的 C2 协议与持久化机制，并在全网终端中完成狩猎", ["脱壳分析", "威胁狩猎", "恶意样本分析"]),
            ("对模糊测试发现的崩溃样本进行可利用性判定并协同产品修复", ["Fuzzing", "二进制漏洞挖掘"]),
        ],
        "certs": ["OSCP", "CISP", "CISSP"],
    },

    "ai_security": {
        "name": "AI/数据安全(新兴)",
        "weight": 12,
        "titles": ["大模型安全工程师", "AI安全研究员", "数据安全工程师", "大模型应用安全工程师"],
        "resp": [
            ("设计大模型应用安全评估方案，对照 OWASP LLM Top 10 开展提示注入、不安全输出、敏感信息泄露等测试", ["大语言模型", "OWASP LLM Top10"]),
            ("建设数据分类分级、脱敏、加密与 DLP 能力，保障训练与推理数据全生命周期安全", ["数据分类分级", "数据安全", "DLP", "密码学应用"]),
            ("设计 RAG 知识库安全架构，实现文档权限隔离、内容过滤、引用溯源与审计", ["RAG检索增强", "身份与访问管理", "安全审计"]),
            ("对 AI Agent 的工具调用实施最小权限、沙箱隔离与高危操作人工确认", ["AI智能体", "零信任架构"]),
            ("使用机器学习/深度学习进行异常检测、告警关联与用户行为分析建模", ["机器学习", "深度学习", "数据分析"]),
            ("跟踪大模型安全、隐私计算与 AI 治理框架前沿，输出研究报告与内部规范", ["隐私合规", "文档撰写"]),
        ],
        "req": [
            ("人工智能、网络安全、数据科学相关专业本科及以上学历，硕士优先", []),
            ("熟悉大语言模型基本原理，具备 Prompt 工程、RAG 与 AI Agent 开发经验", ["大语言模型", "Prompt工程", "RAG检索增强", "AI智能体", "LangChain"]),
            ("熟练掌握 Python，了解 PyTorch 等深度学习框架与常见 ML 建模流程", ["Python", "机器学习", "深度学习"]),
            ("了解 OWASP LLM Top 10、NIST AI RMF/AI 600-1 等 AI 安全与治理框架", ["OWASP LLM Top10", "NIST CSF"]),
            ("熟悉数据安全法、个人信息保护法及数据分类分级落地方法", ["数据安全法", "个人信息保护法", "数据分类分级"]),
            ("有安全运营、数据安全或 NLP 项目实战经验者优先", ["安全运营", "数据安全"]),
            ("具备优秀的论文阅读、实验设计、技术文档撰写与沟通能力", ["文档撰写", "学习能力", "沟通表达"]),
        ],
        "implicit": [
            ("对智能客服/代码助手进行红队测试，验证其是否会被诱导泄露系统提示词或越权调用后端接口", ["OWASP LLM Top10", "AI智能体", "大语言模型"]),
            ("搭建知识库问答系统并在检索层强制按用户密级过滤文档，防止跨级泄密", ["RAG检索增强", "数据分类分级", "身份与访问管理"]),
            ("用无监督模型对实体行为日志建模，发现账号被盗与内部违规访问", ["机器学习", "数据分析", "安全运营"]),
        ],
        "certs": ["CISP", "CISA", "CCSK"],
    },
}

# 通用福利/公司简介片段
BENEFITS = [
    "五险一金、补充商业保险、年终奖、带薪年假、年度体检",
    "弹性工作、技术分享、认证考试报销、清晰的双通道晋升",
    "扁平团队、实战靶场、参与国家级攻防与重大项目机会",
]
COMPANY_INTRO = [
    "国家高新技术企业，专注于网络安全产品与安全运营服务",
    "行业领先的数字化与安全解决方案提供商，服务金融、能源、政企客户",
    "快速成长的科技公司，拥有自建攻防实验室与安全运营中心",
    "专注企业级安全产品研发与交付的技术驱动型公司",
]

PHONE_PREFIX = ["138", "139", "135", "150", "158", "186", "188", "177", "199"]
HR_SURNAMES = ["王", "李", "张", "刘", "陈", "杨", "赵", "黄", "周", "吴"]


def _weighted_choice(rng: random.Random, pairs: List) -> object:
    items = [p[0] for p in pairs]
    weights = [p[1] for p in pairs]
    return rng.choices(items, weights=weights, k=1)[0]


def _maybe_htmlify(lines: List[str], rng: random.Random) -> str:
    """把纯文本 JD 随机包装成带 HTML 噪声的版本（清洗器应能去标签）。"""
    if rng.random() > 0.55:
        text = "\n".join(lines)
    else:
        out: List[str] = ['<div class="job-detail">']
        for line in lines:
            if line.startswith("【"):
                out.append(f"<p><strong>{line}</strong></p>")
            elif line[:2].rstrip(".").isdigit():
                out.append(f"<li>{line}</li>")
            else:
                out.append(f"<p>{line}</p>")
        out.append("</div>")
        text = "\n".join(out)
        text = text.replace(" ", "&nbsp;", rng.randint(3, 12))
    # 全角空格 / 多余空行噪声
    text = text.replace("\n", "\n" * (1 if rng.random() < 0.7 else 2), 2)
    if rng.random() < 0.3:
        text = text.replace("，", "\u3000，", 1)
    return text


def _maybe_contact(text: str, rng: random.Random) -> Tuple[str, int]:
    """约 30% 记录注入虚假联系方式，供脱敏模块处理；返回 (文本, 注入数量)。"""
    if rng.random() > 0.30:
        return text, 0
    phone = rng.choice(PHONE_PREFIX) + "".join(str(rng.randint(0, 9)) for _ in range(8))
    qq = str(rng.randint(10000000, 999999999))
    email = f"hr{rng.randint(100, 9999)}@example.com"  # example.com 为保留测试域名
    surname = rng.choice(HR_SURNAMES)
    extra = (f"\n联系人：{surname}经理　电话：{phone}（微信同号）　"
             f"邮箱：{email}　QQ群：{qq}")
    return text + extra, 3


def _salary_text(level_idx: int, rng: random.Random) -> Tuple[str, float, float]:
    lo, hi = LEVEL_SALARY[level_idx]
    lo = max(3, lo + rng.randint(-1, 1))
    hi = hi + rng.randint(-2, 3)
    style = rng.random()
    if level_idx >= 2 and style < 0.25:
        # 年薪制（万元/年），清洗器换算为月薪 K
        a_lo, a_hi = int(lo * 12 / 10 * 0.9), int(hi * 12 / 10 * 1.1)
        return f"{a_lo}-{a_hi}万元/年", round(a_lo * 10 / 12, 1), round(a_hi * 10 / 12, 1)
    months = rng.choice([12, 13, 14, 15, 16])
    if style < 0.4:
        return f"{lo}-{hi}K·{months}薪", float(lo), float(hi)
    if style < 0.7:
        return f"{lo}-{hi}k", float(lo), float(hi)
    return f"{lo}K-{hi}K", float(lo), float(hi)


def generate(n_records: int = 240, seed: int = 42, run_date: str | None = None) -> List[Dict]:
    """生成 n_records 条带金标的原始 JD 记录。"""
    rng = random.Random(seed)
    run_date = run_date or date.today().isoformat()

    # 校验所有引用技能都在词典中，防止拼写漂移导致金标无法归一
    tax = taxonomy_config()
    valid_skills = {s["name"] for s in tax["skills"]}
    for code, prof in ROLE_PROFILES.items():
        for _, skills in prof["resp"] + prof["req"] + prof["implicit"]:
            for sk in skills:
                if sk not in valid_skills:
                    raise ValueError(f"岗位 {code} 引用了词典中不存在的技能: {sk}")
        for sk in prof["certs"]:
            if sk not in valid_skills:
                raise ValueError(f"岗位 {code} 证书不在词典中: {sk}")

    role_codes = list(ROLE_PROFILES.keys())
    role_weights = [ROLE_PROFILES[c]["weight"] for c in role_codes]
    records: List[Dict] = []

    for i in range(1, n_records + 1):
        code = rng.choices(role_codes, weights=role_weights, k=1)[0]
        prof = ROLE_PROFILES[code]
        level_idx = rng.choices([0, 1, 2, 3], weights=[24, 40, 26, 10], k=1)[0]
        title = rng.choice(prof["titles"])
        city = _weighted_choice(rng, CITIES)
        company = rng.choice(COMPANY_PREFIX) + rng.choice(COMPANY_SUFFIX) + "（模拟）"

        exp = rng.choice(LEVEL_EXP[level_idx])
        edu = rng.choice(LEVEL_EDU[level_idx])
        salary_text, sal_lo, sal_hi = _salary_text(level_idx, rng)

        resp_chosen = rng.sample(prof["resp"], k=min(len(prof["resp"]), rng.randint(5, 7)))
        req_chosen = rng.sample(prof["req"], k=min(len(prof["req"]), rng.randint(6, 8)))
        implicit_chosen = rng.sample(prof["implicit"], k=rng.randint(1, min(2, len(prof["implicit"]))))
        cert_chosen = rng.sample(prof["certs"], k=rng.randint(1, min(2, len(prof["certs"]))))

        gold_detail: Dict[str, Dict[str, str]] = {}

        def _add_gold(skills: List[str], provenance: str, bullet: str) -> None:
            for sk in skills:
                prev = gold_detail.get(sk)
                # 同一技能在隐性与显性 bullet 中重复出现时，以显性证据为准
                if prev is None or (prev["provenance"] == "implicit" and provenance != "implicit"):
                    gold_detail[sk] = {
                        "skill_name": sk,
                        "provenance": provenance,
                        "evidence_bullet": bullet[:200],
                    }

        lines: List[str] = [
            f"【公司简介】{company}，{rng.choice(COMPANY_INTRO)}，办公地点：{city}。",
            f"【岗位名称】{title}",
            f"【工作地点】{city}　【经验要求】{exp}　【学历要求】{edu}",
            "【岗位职责】",
        ]
        for idx, (text, skills) in enumerate(resp_chosen, 1):
            lines.append(f"{idx}. {text}。")
            _add_gold(skills, "explicit_resp", text)
        lines.append("【任职要求】")
        base_reqs = [
            f"学历专业：{edu}及以上学历，计算机、网络安全、通信等相关专业优先（特别优秀者可适当放宽）。",
            f"经验要求：{exp}相关工作经验。",
        ]
        for br in base_reqs:
            lines.append(f"- {br}")
        for text, skills in req_chosen:
            lines.append(f"- {text}。")
            _add_gold(skills, "explicit_req", text)
        for text, skills in implicit_chosen:
            lines.append(f"- 加分/实际工作场景：{text}。")
            _add_gold(skills, "implicit", text)
        cert_text = f"持有 {'、'.join(cert_chosen)} 等证书者优先"
        lines.append(f"- 证书加分：{cert_text}。")
        _add_gold(cert_chosen, "explicit_cert", cert_text)
        lines.append("【薪酬福利】" + salary_text + "，" + rng.choice(BENEFITS) + "。")

        raw_text = _maybe_htmlify(lines, rng)
        raw_text, n_contacts = _maybe_contact(raw_text, rng)

        # 同一技能只保留一条金标（显性证据优先），顺序按首次出现
        gold_skills = list(gold_detail.keys())

        records.append({
            "jd_id": f"syn_{i:04d}",
            "source": "synthetic",
            "source_url": "",
            "collected_at": run_date,
            "title": title,
            "company": company,
            "city": city,
            "salary_text": salary_text,
            "experience": exp,
            "education": edu,
            "role_family": code,
            "role_family_name": prof["name"],
            "jd_text": raw_text,
            "is_synthetic": True,
            "gold_skills": gold_skills,
            "gold_skill_detail": list(gold_detail.values()),
            "gold_fields": {
                "city": city,
                "experience": exp,
                "education": edu,
                "salary_min_k": sal_lo,
                "salary_max_k": sal_hi,
                "role_family": code,
            },
            "_injected_contacts": n_contacts,
        })

    logger.info("生成合成 JD %d 条（seed=%s），岗位族 %d 个", n_records, seed, len(ROLE_PROFILES))
    return records
