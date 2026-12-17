"""系统配置 · 数据字典：供全系统调用的树形字典服务。

典型用法::

    from src.system_dict import get_options, get_tree, list_dictionaries

    platforms = get_options("platform")
    alerts = get_options("alert_level", template="inventory_alert")
    tree = get_tree("platform")
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.system_dict.constants import (
    DEFAULT_TEMPLATE_SCOPE,
    SCOPE_PUBLIC,
    TEMPLATE_SCOPE_LABELS,
    normalize_template_scope,
)
from src.system_dict.store import DictStore

__all__ = [
    "SCOPE_PUBLIC",
    "DEFAULT_TEMPLATE_SCOPE",
    "TEMPLATE_SCOPE_LABELS",
    "normalize_template_scope",
    "DictStore",
    "get_store",
    "reset_store",
    "list_dictionaries",
    "get_tree",
    "get_options",
    "get_node",
    "add_node",
    "update_node",
    "delete_node",
]

_store: DictStore | None = None


def get_store(db_path: Path | None = None) -> DictStore:
    """获取全局 DictStore 单例（测试可传入临时路径后 reset）。"""
    global _store
    if db_path is not None:
        _store = DictStore(db_path=db_path)
        return _store
    if _store is None:
        _store = DictStore()
    return _store


def reset_store() -> None:
    """重置单例（测试用）。"""
    global _store
    _store = None


def list_dictionaries(*, enabled_only: bool = False) -> list[dict[str, Any]]:
    """列出根级字典类型。"""
    return get_store().list_roots(enabled_only=enabled_only)


def get_tree(
    code: str,
    *,
    template: str | None = None,
    enabled_only: bool = True,
) -> dict[str, Any] | None:
    """按字典 code 获取树（含 children）。"""
    return get_store().get_subtree(
        code, template=template, enabled_only=enabled_only
    )


def get_options(
    code: str,
    *,
    template: str | None = None,
    enabled_only: bool = True,
) -> list[dict[str, Any]]:
    """按字典 code 获取扁平选项列表（供下拉/业务调用）。"""
    return get_store().get_options(
        code, template=template, enabled_only=enabled_only
    )


def get_node(node_id: str) -> dict[str, Any] | None:
    return get_store().get_node(node_id)


def add_node(**kwargs: Any) -> str:
    return get_store().add_node(**kwargs)


def update_node(node_id: str, **kwargs: Any) -> bool:
    return get_store().update_node(node_id, **kwargs)


def delete_node(node_id: str) -> bool:
    return get_store().delete_node(node_id)
