"""数据字典 SQLite 存储：树形节点 + 模板范围。

设计对齐 metrics_store：
- 开发模式：项目根 data/system_dict.db
- 打包模式：exe 同目录 data/system_dict.db
- 自动建表；首次空库写入种子数据
"""

from __future__ import annotations

import json
import sqlite3
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from src.observability.logger import get_logger
from src.system_dict.constants import (
    SEED_DICTIONARIES,
    normalize_template_scope,
    scope_allows,
)

logger = get_logger()


def _resolve_db_path() -> Path:
    """获取字典数据库路径。"""
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent.parent.parent
    data_dir = base / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "system_dict.db"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class DictStore:
    """数据字典持久化与查询。"""

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = db_path or _resolve_db_path()
        self._init_db()
        self._seed_if_empty()
        logger.info(f"数据字典数据库初始化完成：{self._db_path}")

    @contextmanager
    def _get_conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._get_conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS dict_nodes (
                    id TEXT PRIMARY KEY,
                    parent_id TEXT,
                    code TEXT NOT NULL,
                    label TEXT NOT NULL,
                    value TEXT DEFAULT '',
                    sort_order INTEGER DEFAULT 0,
                    enabled INTEGER DEFAULT 1,
                    template_scope TEXT NOT NULL DEFAULT '["public"]',
                    remark TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (parent_id) REFERENCES dict_nodes(id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_dict_parent ON dict_nodes(parent_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_dict_code ON dict_nodes(code)"
            )

    def _seed_if_empty(self) -> None:
        with self._get_conn() as conn:
            count = conn.execute("SELECT COUNT(*) AS c FROM dict_nodes").fetchone()["c"]
            if count > 0:
                return
            for sort_i, root in enumerate(SEED_DICTIONARIES):
                self._insert_seed_node(conn, root, parent_id=None, sort_order=sort_i)
            logger.info(f"数据字典已写入 {len(SEED_DICTIONARIES)} 个种子字典")

    def _insert_seed_node(
        self,
        conn: sqlite3.Connection,
        node: dict[str, Any],
        parent_id: str | None,
        sort_order: int,
    ) -> str:
        node_id = str(uuid.uuid4())
        now = _now()
        scope = normalize_template_scope(node.get("template_scope"))
        # 子节点默认继承父节点范围：种子里子项未写 scope 时用父级已写入值
        if parent_id and "template_scope" not in node:
            parent_row = conn.execute(
                "SELECT template_scope FROM dict_nodes WHERE id = ?", (parent_id,)
            ).fetchone()
            if parent_row:
                scope = json.loads(parent_row["template_scope"])
        conn.execute(
            """
            INSERT INTO dict_nodes (
                id, parent_id, code, label, value, sort_order, enabled,
                template_scope, remark, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
            """,
            (
                node_id,
                parent_id,
                node["code"],
                node["label"],
                node.get("value", node.get("label", "")),
                sort_order,
                json.dumps(scope, ensure_ascii=False),
                node.get("remark", ""),
                now,
                now,
            ),
        )
        for child_i, child in enumerate(node.get("children") or []):
            # 子项继承根字典的 template_scope（若自身未指定）
            child_payload = dict(child)
            if "template_scope" not in child_payload:
                child_payload["template_scope"] = scope
            self._insert_seed_node(conn, child_payload, node_id, child_i)
        return node_id

    # ---- 序列化 ----

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "parent_id": row["parent_id"],
            "code": row["code"],
            "label": row["label"],
            "value": row["value"] or "",
            "sort_order": row["sort_order"],
            "enabled": bool(row["enabled"]),
            "template_scope": json.loads(row["template_scope"] or '["public"]'),
            "remark": row["remark"] or "",
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    # ---- 查询 ----

    def list_roots(self, *, enabled_only: bool = False) -> list[dict[str, Any]]:
        """列出所有根字典（字典类型）。"""
        sql = "SELECT * FROM dict_nodes WHERE parent_id IS NULL"
        if enabled_only:
            sql += " AND enabled = 1"
        sql += " ORDER BY sort_order ASC, label ASC"
        with self._get_conn() as conn:
            rows = conn.execute(sql).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM dict_nodes WHERE id = ?", (node_id,)
            ).fetchone()
        return self._row_to_dict(row) if row else None

    def get_root_by_code(self, code: str) -> dict[str, Any] | None:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM dict_nodes WHERE parent_id IS NULL AND code = ?",
                (code,),
            ).fetchone()
        return self._row_to_dict(row) if row else None

    def list_children(self, parent_id: str) -> list[dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                """
                SELECT * FROM dict_nodes
                WHERE parent_id = ?
                ORDER BY sort_order ASC, label ASC
                """,
                (parent_id,),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_subtree(
        self,
        root_code: str,
        *,
        template: str | None = None,
        enabled_only: bool = True,
    ) -> dict[str, Any] | None:
        """按根 code 取整棵树；可按模板范围过滤。"""
        root = self.get_root_by_code(root_code)
        if root is None:
            return None
        if enabled_only and not root["enabled"]:
            return None
        if not scope_allows(root["template_scope"], template):
            return None

        def attach(node: dict[str, Any]) -> dict[str, Any]:
            children = []
            for child in self.list_children(node["id"]):
                if enabled_only and not child["enabled"]:
                    continue
                if not scope_allows(child["template_scope"], template):
                    continue
                children.append(attach(child))
            out = dict(node)
            out["children"] = children
            return out

        return attach(root)

    def get_options(
        self,
        root_code: str,
        *,
        template: str | None = None,
        enabled_only: bool = True,
        flat: bool = True,
    ) -> list[dict[str, Any]]:
        """取字典选项。

        flat=True 时深度优先展平所有叶子与中间节点（含 value），
        供下拉框使用；每项含 code/label/value/depth。
        """
        tree = self.get_subtree(
            root_code, template=template, enabled_only=enabled_only
        )
        if tree is None:
            return []

        result: list[dict[str, Any]] = []

        def walk(node: dict[str, Any], depth: int) -> None:
            # 跳过根节点本身，只返回项
            if depth > 0:
                result.append(
                    {
                        "id": node["id"],
                        "code": node["code"],
                        "label": node["label"],
                        "value": node["value"] or node["label"],
                        "depth": depth,
                        "parent_id": node["parent_id"],
                        "template_scope": node["template_scope"],
                    }
                )
            for child in node.get("children") or []:
                walk(child, depth + 1)

        walk(tree, 0)
        if not flat:
            return [tree]
        return result

    # ---- 写操作 ----

    def add_node(
        self,
        *,
        code: str,
        label: str,
        parent_id: str | None = None,
        value: str = "",
        sort_order: int | None = None,
        enabled: bool = True,
        template_scope: list[str] | None = None,
        remark: str = "",
    ) -> str:
        """新增节点；parent_id=None 时为根字典。返回新 id。"""
        code = code.strip()
        label = label.strip()
        if not code or not label:
            raise ValueError("code 与 label 不能为空")

        scope = normalize_template_scope(template_scope)
        # 子节点未指定时继承父节点范围
        if parent_id and template_scope is None:
            parent = self.get_node(parent_id)
            if parent is None:
                raise ValueError(f"父节点不存在: {parent_id}")
            scope = parent["template_scope"]

        with self._get_conn() as conn:
            if parent_id is None:
                exists = conn.execute(
                    "SELECT 1 FROM dict_nodes WHERE parent_id IS NULL AND code = ?",
                    (code,),
                ).fetchone()
                if exists:
                    raise ValueError(f"根字典 code 已存在: {code}")
            else:
                parent_row = conn.execute(
                    "SELECT 1 FROM dict_nodes WHERE id = ?", (parent_id,)
                ).fetchone()
                if parent_row is None:
                    raise ValueError(f"父节点不存在: {parent_id}")
                sibling = conn.execute(
                    """
                    SELECT 1 FROM dict_nodes
                    WHERE parent_id = ? AND code = ?
                    """,
                    (parent_id, code),
                ).fetchone()
                if sibling:
                    raise ValueError(f"同级 code 已存在: {code}")

            if sort_order is None:
                if parent_id is None:
                    row = conn.execute(
                        "SELECT COALESCE(MAX(sort_order), -1) AS m FROM dict_nodes "
                        "WHERE parent_id IS NULL"
                    ).fetchone()
                else:
                    row = conn.execute(
                        "SELECT COALESCE(MAX(sort_order), -1) AS m FROM dict_nodes "
                        "WHERE parent_id = ?",
                        (parent_id,),
                    ).fetchone()
                sort_order = int(row["m"]) + 1

            node_id = str(uuid.uuid4())
            now = _now()
            conn.execute(
                """
                INSERT INTO dict_nodes (
                    id, parent_id, code, label, value, sort_order, enabled,
                    template_scope, remark, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    node_id,
                    parent_id,
                    code,
                    label,
                    value or label,
                    sort_order,
                    1 if enabled else 0,
                    json.dumps(scope, ensure_ascii=False),
                    remark,
                    now,
                    now,
                ),
            )
        return node_id

    def update_node(
        self,
        node_id: str,
        *,
        code: str | None = None,
        label: str | None = None,
        value: str | None = None,
        sort_order: int | None = None,
        enabled: bool | None = None,
        template_scope: list[str] | None = None,
        remark: str | None = None,
        parent_id: str | None | object = ...,  # type: ignore[assignment]
    ) -> bool:
        """更新节点字段；返回是否找到并更新。

        parent_id 传 Ellipsis 表示不改；传 None 表示移到根（慎用）。
        """
        node = self.get_node(node_id)
        if node is None:
            return False

        new_code = code.strip() if code is not None else node["code"]
        new_label = label.strip() if label is not None else node["label"]
        new_value = value if value is not None else node["value"]
        new_sort = sort_order if sort_order is not None else node["sort_order"]
        new_enabled = enabled if enabled is not None else node["enabled"]
        new_scope = (
            normalize_template_scope(template_scope)
            if template_scope is not None
            else node["template_scope"]
        )
        new_remark = remark if remark is not None else node["remark"]
        new_parent = node["parent_id"] if parent_id is ... else parent_id

        if not new_code or not new_label:
            raise ValueError("code 与 label 不能为空")
        if new_parent == node_id:
            raise ValueError("不能将节点设为自己的父节点")

        with self._get_conn() as conn:
            # 防环：新父不能是自己的子孙
            if new_parent is not None and new_parent != node["parent_id"]:
                if self._is_descendant(conn, ancestor_id=node_id, node_id=new_parent):
                    raise ValueError("不能将节点移动到其子树下")

            # code 唯一性（同级）
            if new_parent is None:
                clash = conn.execute(
                    """
                    SELECT 1 FROM dict_nodes
                    WHERE parent_id IS NULL AND code = ? AND id != ?
                    """,
                    (new_code, node_id),
                ).fetchone()
            else:
                clash = conn.execute(
                    """
                    SELECT 1 FROM dict_nodes
                    WHERE parent_id = ? AND code = ? AND id != ?
                    """,
                    (new_parent, new_code, node_id),
                ).fetchone()
            if clash:
                raise ValueError(f"同级 code 已存在: {new_code}")

            conn.execute(
                """
                UPDATE dict_nodes SET
                    parent_id = ?, code = ?, label = ?, value = ?,
                    sort_order = ?, enabled = ?, template_scope = ?,
                    remark = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    new_parent,
                    new_code,
                    new_label,
                    new_value,
                    new_sort,
                    1 if new_enabled else 0,
                    json.dumps(new_scope, ensure_ascii=False),
                    new_remark,
                    _now(),
                    node_id,
                ),
            )
        return True

    @staticmethod
    def _is_descendant(
        conn: sqlite3.Connection, *, ancestor_id: str, node_id: str
    ) -> bool:
        """node_id 是否在 ancestor_id 的子树中。"""
        current = node_id
        seen: set[str] = set()
        while current:
            if current == ancestor_id:
                return True
            if current in seen:
                break
            seen.add(current)
            row = conn.execute(
                "SELECT parent_id FROM dict_nodes WHERE id = ?", (current,)
            ).fetchone()
            if row is None:
                break
            current = row["parent_id"]
        return False

    def delete_node(self, node_id: str) -> bool:
        """删除节点及其子树（FK CASCADE）。"""
        with self._get_conn() as conn:
            cur = conn.execute("DELETE FROM dict_nodes WHERE id = ?", (node_id,))
            return cur.rowcount > 0
