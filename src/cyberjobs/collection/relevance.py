# -*- coding: utf-8 -*-
"""真实招聘 JD 的岗位相关性规则筛选（独立于技能词典，避免循环论证）。

背景：政府公共招聘网的全文关键词检索会召回大量“同词异义”岗位，例如检索
“安全工程师”会命中化工 EHS/注册安全工程师，检索“安全服务”会命中酒店保安、
企业消防员，检索“运维工程师”会命中电气/风电/设备运维。为保证最终市场统计
确实面向“网络工程 / 网络安全 / IT 运维”岗位族，这里用一套**可审计的显式规则**
对 ``site_mohrss`` 记录做相关性判定：

1. 标题含强 IT/网安信号 → 直接纳入（tier=title_strong_it）；
2. 标题含明确非 IT 信号（保安/消防/EHS/销售/人事/蓝领工种等）→ 直接排除
   （tier=title_non_it），但第 1 条优先（例如“网络安全销售”仍纳入）；
3. 歧义标题（“安全工程师/运维工程师/工程师/专员”等）→ 用正文的 IT 信号词与
   EHS/物理工种信号词的计数对比裁决，并要求最低 IT 证据；
4. 正文过短（默认 <30 字）证据不足 → 排除（tier=too_short）。

每条判定都返回 ``(relevant, tier, reasons, it_hits, ehs_hits)``，清洗阶段会把
全部 mohrss 记录的判定结果落盘为 ``mohrss_relevance_audit.csv``，便于人工抽检、
复算与在报告中披露筛选误差。该规则是**相关性筛选器，不是技能抽取器**：它只使用
岗位名称与少量独立领域词表，不使用 156 项技能分类词典的抽取结果。
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

# 标题强信号：出现即认为属于网络/安全/IT 岗位族
STRONG_TITLE_RE = re.compile(
    r"网络安全|信息安全|网络信息安全|网络工程师|网络运维|网络管理|网络技术|网络维护|"
    r"网络规划|网络架构|网络优化|网络实施|网管|渗透测试|渗透|安全运维|安全运营|"
    r"安全开发|安全研究|数据安全|等保|等级保护|应急响应|威胁情报|攻防|"
    r"安全审计|安全测评|安全服务工程师|安全产品|Web安全|主机安全|工控安全|"
    r"IT工程师|IT运维|IT支持|IT担当|IT专员|信息技术|信息工程师|信息安全工程师|"
    r"系统运维|系统集成|系统工程师|数据库运维|数据库管理|运维开发|DevOps|"
    r"Linux|云计算|云运维|云平台|云工程师|弱电|智能化|综合布线|安防监控|监控运维|"
    r"通信工程师|数据通信|桌面运维|驻场运维|机房运维|计算机|软件工程师|软件开发|"
    r"算法工程师|大数据|人工智能|机器学习|前端|后端|测试工程师|Java|Python|Go工程师"
)

# 标题明确非 IT（强 IT 信号优先于本表）
NON_IT_TITLE_RE = re.compile(
    r"保安|门卫|保洁|消防员|专职消防|消防|安全服务员|服务员|店员|导购|营业员|"
    r"司机|厨师|普工|操作工|装配工|焊工|电工|钳工|车工|铣工|磨工|铆工|铸工|"
    r"风电|光伏|储能|锅炉|压力容器|起重|叉车|挖掘机|装载机|"
    r"销售经理|销售代表|销售员|销售总监|销售顾问|客户经理|客户代表|商务专员|"
    r"置业顾问|房产|中介|保险|招聘顾问|猎头|人事|人力资源|行政|文员|内勤|文秘|"
    r"助理|客服|话务|主播|带货|配送|快递|外卖|仓储|库管|会计|出纳|财务|"
    r"党建|纪检|医生|护士|药师|教师|教练|美容|美发|餐饮|后厨|学徒工"
)

# 歧义标题：需要结合正文裁决
AMBIGUOUS_TITLE_RE = re.compile(
    r"安全工程师|安全专员|安全管理员|安全员|运维工程师|运维|技术支持|售后|售前|"
    r"工程师|专员|技术员|管理员|经理|主管|储备干部|管培生|信息员|维护"
)

# 正文：网络安全强信号（数字空间安全）
CYBER_BODY_RE = re.compile(
    r"网络安全|信息安全|网络攻击|网络攻防|渗透测试|漏洞挖掘|漏洞扫描|漏洞修复|"
    r"Web安全|主机安全|数据安全|个人信息保护|等级保护|等保|安全运营|安全运维|"
    r"应急响应|态势感知|威胁情报|恶意代码|木马|病毒查杀|入侵检测|入侵防御|"
    r"防火墙|WAF|VPN|SOC|SIEM|EDR|零信任|安全审计|加密|身份认证|访问控制|"
    r"安全基线|安全策略|安全设备|攻防演练|代码审计"
)

# 正文：通用 IT/网络信号
IT_BODY_RE = re.compile(
    r"计算机|网络|服务器|交换机|路由器|防火墙|Linux|Windows|Unix|数据库|SQL|"
    r"局域网|广域网|以太网|TCP/IP|运维|机房|信息系统|信息化|中间件|虚拟化|存储|备份|"
    r"桌面|打印机|监控系统|综合布线|弱电|软硬件|电脑|办公设备|终端|系统安装|"
    r"Python|Java|Go|Shell|自动化脚本|"
    r"云计算|容器|Docker|Kubernetes|Nginx|网关|域名|DHCP|DNS|HTTP"
)

# 正文：EHS / 物理安全 / 蓝领工种信号（与网络安全“同词异义”的主要来源）
EHS_BODY_RE = re.compile(
    r"化工|危化|危险化学品|化学品|矿山|矿业|煤矿|非煤|冶金|钢铁|建筑施工|工程施工|"
    r"EHS|HSE|注册安全工程师|安全生产|消防安全|消防设施|消防控制室|隐患排查|"
    r"危险源|特种作业|锅炉|压力容器|压力管道|电梯|起重|机械伤害|机械防护|LOTO|"
    r"风电|发电机组|汽轮机|仪表工|DCS|PLC|SCADA|焊工|电工|登高|输电|配电|变电|"
    r"土木|土建|施工|质量体系|ISO45001|ISO14001|环保|职业健康|安全员证|C证"
)

# 标题里出现这些词时，即便有歧义也优先按 EHS 处理（除非标题同时有强 IT 信号）
EHS_TITLE_RE = re.compile(
    r"EHS|HSE|安环|安全员|注册安全工程师|消防|电气|设备运维|机械|化工|矿山|"
    r"风电|仪表|土木|土建|施工"
)


def decide_relevance(title: str, jd_text: str, *, min_jd_chars: int = 30
                     ) -> Tuple[bool, str, List[str], int, int]:
    """判定单条 mohrss 岗位是否属于目标岗位域。

    返回 ``(是否相关, 分层标签, 原因列表, IT信号命中次数, EHS信号命中次数)``。
    命中次数按“不同正则出现次数”粗略统计（用于审计，不用于统计推断）。
    """
    t = (title or "").strip()
    body = jd_text or ""
    reasons: List[str] = []
    body_len = len(re.sub(r"\s", "", body))

    # 标题信号优先于长度门槛：短 JD 也可能是标题明确的网络/安全岗
    strong = STRONG_TITLE_RE.search(t)
    if strong:
        return True, "title_strong_it", [f"标题命中强IT/网安信号:{strong.group(0)}"], 0, 0

    non_it = NON_IT_TITLE_RE.search(t)
    if non_it:
        # 标题明确非 IT；仍检查正文是否有强网安短语（例如行政岗但实际是安全运营团队）
        cyber = CYBER_BODY_RE.search(body)
        if cyber and IT_BODY_RE.search(body):
            return True, "body_cyber_override", [
                f"标题含非IT词 {non_it.group(0)}，但正文含强网安信号:{cyber.group(0)}"], 0, 0
        return False, "title_non_it", [f"标题命中明确非IT信号:{non_it.group(0)}"], 0, 0

    if body_len < min_jd_chars:
        return False, "too_short", [f"正文少于 {min_jd_chars} 字，证据不足"], 0, 0

    cyber_hits = len(CYBER_BODY_RE.findall(body))
    it_hits = len(IT_BODY_RE.findall(body))
    ehs_hits = len(EHS_BODY_RE.findall(body))

    # 歧义标题（或无标题信号）：正文出现明确数字安全信号即可纳入
    # （如“个人信息保护合规审计师”，其正文未必出现通用 IT 词）
    if cyber_hits >= 1:
        return True, "body_cyber_context", [
            f"正文网安信号 {cyber_hits} 次、IT信号 {it_hits} 次"], it_hits, ehs_hits

    if EHS_TITLE_RE.search(t) and it_hits < 2:
        return False, "title_ehs", [
            f"标题属EHS/物理工种且IT证据不足（IT={it_hits}, EHS={ehs_hits}）"], it_hits, ehs_hits

    if AMBIGUOUS_TITLE_RE.search(t):
        if ehs_hits >= 1 and it_hits < 2:
            return False, "body_ehs_context", [
                f"EHS信号占优（IT={it_hits}, EHS={ehs_hits}）"], it_hits, ehs_hits
        if it_hits >= 2 and it_hits > ehs_hits:
            return True, "body_it_context", [
                f"IT信号占优（IT={it_hits}, EHS={ehs_hits}）"], it_hits, ehs_hits
        if it_hits >= 1 and ehs_hits == 0:
            return True, "body_it_weak", [
                f"仅有弱IT证据（IT={it_hits}, EHS={ehs_hits}）"], it_hits, ehs_hits
        return False, "ambiguous_insufficient", [
            f"歧义标题且证据不足（IT={it_hits}, EHS={ehs_hits}, cyber={cyber_hits}）"], \
            it_hits, ehs_hits

    # 标题完全无信号（罕见）：要求正文至少 3 个 IT 命中且无 EHS 主导
    if it_hits >= 3 and it_hits > ehs_hits * 2:
        return True, "body_it_context", [
            f"无标题信号，正文IT证据充分（IT={it_hits}, EHS={ehs_hits}）"], it_hits, ehs_hits
    return False, "no_signal", [
        f"标题与正文均无足够IT/网安信号（IT={it_hits}, EHS={ehs_hits}）"], it_hits, ehs_hits
