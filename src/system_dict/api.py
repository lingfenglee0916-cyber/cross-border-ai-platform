"""数据字典 FastAPI 路由：挂到卡片回调服务，供 HTTP 全系统调用。

权限说明：本仓库无独立 RBAC；管理写接口与本地 GUI「系统配置」同属运维面，
不做额外鉴权（与回调服务其它端点一致）。生产若需鉴权可在反向代理层加。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.system_dict import (
    TEMPLATE_SCOPE_LABELS,
    add_node,
    delete_node,
    get_node,
    get_options,
    get_tree,
    list_dictionaries,
    update_node,
)
from src.system_dict.constants import normalize_template_scope

router = APIRouter(prefix="/api/dict", tags=["system-dict"])


class NodeCreateBody(BaseModel):
    code: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1)
    parent_id: str | None = None
    value: str = ""
    sort_order: int | None = None
    enabled: bool = True
    template_scope: list[str] | None = None
    remark: str = ""


class NodeUpdateBody(BaseModel):
    code: str | None = None
    label: str | None = None
    value: str | None = None
    sort_order: int | None = None
    enabled: bool | None = None
    template_scope: list[str] | None = None
    remark: str | None = None
    parent_id: str | None = None
    move_parent: bool = Field(
        False,
        description="为 True 时才应用 parent_id（含设为 null 迁到根）",
    )


@router.get("/scopes")
def api_list_scopes() -> dict[str, Any]:
    """返回可用的使用模板范围枚举。"""
    return {
        "scopes": [
            {"key": k, "label": v} for k, v in TEMPLATE_SCOPE_LABELS.items()
        ]
    }


@router.get("")
def api_list_dictionaries(
    enabled_only: bool = Query(False, description="仅返回启用的根字典"),
) -> dict[str, Any]:
    return {"items": list_dictionaries(enabled_only=enabled_only)}


# /nodes* 必须注册在 /{code} 之前，避免被动态路由吞掉
@router.get("/nodes/{node_id}")
def api_get_node(node_id: str) -> dict[str, Any]:
    node = get_node(node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="节点不存在")
    return node


@router.post("/nodes")
def api_create_node(body: NodeCreateBody) -> dict[str, Any]:
    try:
        scope = (
            normalize_template_scope(body.template_scope)
            if body.template_scope is not None
            else None
        )
        node_id = add_node(
            code=body.code,
            label=body.label,
            parent_id=body.parent_id,
            value=body.value,
            sort_order=body.sort_order,
            enabled=body.enabled,
            template_scope=scope,
            remark=body.remark,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    node = get_node(node_id)
    return {"id": node_id, "node": node}


@router.put("/nodes/{node_id}")
def api_update_node(node_id: str, body: NodeUpdateBody) -> dict[str, Any]:
    kwargs: dict[str, Any] = {}
    if body.code is not None:
        kwargs["code"] = body.code
    if body.label is not None:
        kwargs["label"] = body.label
    if body.value is not None:
        kwargs["value"] = body.value
    if body.sort_order is not None:
        kwargs["sort_order"] = body.sort_order
    if body.enabled is not None:
        kwargs["enabled"] = body.enabled
    if body.template_scope is not None:
        kwargs["template_scope"] = normalize_template_scope(body.template_scope)
    if body.remark is not None:
        kwargs["remark"] = body.remark
    if body.move_parent:
        kwargs["parent_id"] = body.parent_id
    try:
        ok = update_node(node_id, **kwargs)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    if not ok:
        raise HTTPException(status_code=404, detail="节点不存在")
    return {"ok": True, "node": get_node(node_id)}


@router.delete("/nodes/{node_id}")
def api_delete_node(node_id: str) -> dict[str, Any]:
    ok = delete_node(node_id)
    if not ok:
        raise HTTPException(status_code=404, detail="节点不存在")
    return {"ok": True, "id": node_id}


@router.get("/{code}")
def api_get_options(
    code: str,
    template: str | None = Query(
        None, description="使用模板范围过滤；不传则不过滤"
    ),
    enabled_only: bool = Query(True),
) -> dict[str, Any]:
    items = get_options(code, template=template, enabled_only=enabled_only)
    return {"code": code, "template": template, "items": items}


@router.get("/{code}/tree")
def api_get_tree(
    code: str,
    template: str | None = Query(None),
    enabled_only: bool = Query(True),
) -> dict[str, Any]:
    tree = get_tree(code, template=template, enabled_only=enabled_only)
    if tree is None:
        raise HTTPException(status_code=404, detail=f"字典不存在或不可见: {code}")
    return {"code": code, "tree": tree}
