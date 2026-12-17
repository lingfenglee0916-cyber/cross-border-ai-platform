"""数据字典常量：模板范围与种子数据。

模板范围 key 对齐现有卡片模板（card_templates）与 Prompt 模板域，
避免另起一套命名；默认公开（public）。
"""

from __future__ import annotations

from typing import Any

# ============ 使用模板范围 ============
SCOPE_PUBLIC = "public"

TEMPLATE_SCOPE_LABELS: dict[str, str] = {
    SCOPE_PUBLIC: "公开（全系统）",
    "inventory_alert": "库存预警卡片",
    "selection_report": "选品报告卡片",
    "daily_report": "日报卡片",
    "approval": "审批卡片",
    "ai_analysis": "AI 分析卡片",
    "ai_insight": "AI 洞察卡片",
    "anomaly_alert": "异常预警卡片",
    "orchestration": "编排联动卡片",
    "prompt_selection": "选品 Prompt",
    "prompt_insight": "洞察 Prompt",
    "prompt_listing": "Listing Prompt",
}

DEFAULT_TEMPLATE_SCOPE: list[str] = [SCOPE_PUBLIC]


def normalize_template_scope(scope: list[str] | str | None) -> list[str]:
    """规范化模板范围列表；空/无效时回落为公开。"""
    if scope is None:
        return list(DEFAULT_TEMPLATE_SCOPE)
    if isinstance(scope, str):
        raw = [s.strip() for s in scope.split(",") if s.strip()]
    else:
        raw = [str(s).strip() for s in scope if str(s).strip()]
    if not raw:
        return list(DEFAULT_TEMPLATE_SCOPE)
    # 含 public 时只保留 public，避免冗余
    if SCOPE_PUBLIC in raw:
        return [SCOPE_PUBLIC]
    known = set(TEMPLATE_SCOPE_LABELS)
    filtered = [s for s in raw if s in known]
    return filtered or list(DEFAULT_TEMPLATE_SCOPE)


def scope_allows(scope: list[str], template: str | None) -> bool:
    """判断字典节点在指定模板下是否可见。

    Args:
        scope: 节点的模板范围
        template: 调用方模板 key；None 表示管理端/全量读取（不过滤）
    """
    if template is None:
        return True
    if SCOPE_PUBLIC in scope:
        return True
    return template in scope


# ============ 种子数据（对齐 table_schema 已有单选选项）============
# 每项：根字典 + 子项列表；子项可再嵌套 children
SEED_DICTIONARIES: list[dict[str, Any]] = [
    {
        "code": "platform",
        "label": "跨境电商平台",
        "remark": "对齐多维表格「来源平台/平台」单选",
        "template_scope": [SCOPE_PUBLIC],
        "children": [
            {"code": "amazon", "label": "亚马逊", "value": "亚马逊"},
            {"code": "walmart", "label": "沃尔玛", "value": "沃尔玛"},
            {"code": "wayfair", "label": "Wayfair", "value": "Wayfair"},
            {"code": "tiktok", "label": "TikTok Shop", "value": "TikTok Shop"},
            {"code": "dtc", "label": "独立站", "value": "独立站"},
        ],
    },
    {
        "code": "alert_level",
        "label": "库存预警等级",
        "remark": "对齐库存预警表「预警等级」与卡片颜色映射",
        "template_scope": ["inventory_alert", "anomaly_alert"],
        "children": [
            {"code": "normal", "label": "正常", "value": "正常"},
            {"code": "watch", "label": "关注", "value": "关注"},
            {"code": "warning", "label": "预警", "value": "预警"},
            {"code": "critical", "label": "紧急", "value": "紧急"},
        ],
    },
    {
        "code": "market_capacity",
        "label": "市场容量",
        "remark": "对齐选品池「市场容量」",
        "template_scope": ["selection_report", "ai_analysis", "prompt_selection"],
        "children": [
            {"code": "high", "label": "高", "value": "高"},
            {"code": "mid", "label": "中", "value": "中"},
            {"code": "low", "label": "低", "value": "低"},
        ],
    },
    {
        "code": "competition",
        "label": "竞争强度",
        "remark": "对齐选品池「竞争强度」",
        "template_scope": ["selection_report", "ai_analysis", "prompt_selection"],
        "children": [
            {"code": "fierce", "label": "激烈", "value": "激烈"},
            {"code": "medium", "label": "中等", "value": "中等"},
            {"code": "blue_ocean", "label": "蓝海", "value": "蓝海"},
        ],
    },
    {
        "code": "selection_status",
        "label": "选品状态",
        "template_scope": ["selection_report", "approval"],
        "children": [
            {"code": "pending", "label": "待审核", "value": "待审核"},
            {"code": "approved", "label": "已通过", "value": "已通过"},
            {"code": "rejected", "label": "已驳回", "value": "已驳回"},
            {"code": "purchased", "label": "已采购", "value": "已采购"},
        ],
    },
    {
        "code": "anomaly_flag",
        "label": "异常标记",
        "template_scope": ["daily_report", "ai_insight", "anomaly_alert"],
        "children": [
            {"code": "ok", "label": "正常", "value": "正常"},
            {"code": "sales_drop", "label": "销量下跌", "value": "销量下跌"},
            {"code": "stock_low", "label": "库存告急", "value": "库存告急"},
            {"code": "acos_high", "label": "ACoS过高", "value": "ACoS过高"},
        ],
    },
    {
        "code": "enable_status",
        "label": "启用状态",
        "remark": "对齐采集配置表",
        "template_scope": [SCOPE_PUBLIC],
        "children": [
            {"code": "on", "label": "启用", "value": "启用"},
            {"code": "off", "label": "停用", "value": "停用"},
        ],
    },
]
