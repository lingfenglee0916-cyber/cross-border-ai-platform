"""系统数据字典单元测试。"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.system_dict import (
    SCOPE_PUBLIC,
    DictStore,
    add_node,
    delete_node,
    get_options,
    get_store,
    get_tree,
    list_dictionaries,
    reset_store,
    update_node,
)
from src.system_dict.constants import normalize_template_scope, scope_allows


@pytest.fixture
def store(tmp_path: Path) -> DictStore:
    reset_store()
    s = get_store(db_path=tmp_path / "system_dict.db")
    yield s
    reset_store()


class TestScopeHelpers:
    def test_normalize_default_public(self) -> None:
        assert normalize_template_scope(None) == [SCOPE_PUBLIC]
        assert normalize_template_scope([]) == [SCOPE_PUBLIC]

    def test_public_collapses(self) -> None:
        assert normalize_template_scope(["public", "inventory_alert"]) == [
            SCOPE_PUBLIC
        ]

    def test_scope_allows(self) -> None:
        assert scope_allows([SCOPE_PUBLIC], "inventory_alert")
        assert scope_allows(["inventory_alert"], "inventory_alert")
        assert not scope_allows(["inventory_alert"], "daily_report")
        assert scope_allows(["inventory_alert"], None)


class TestDictStore:
    def test_seed_roots(self, store: DictStore) -> None:
        roots = store.list_roots()
        codes = {r["code"] for r in roots}
        assert "platform" in codes
        assert "alert_level" in codes

    def test_platform_options(self, store: DictStore) -> None:
        opts = store.get_options("platform")
        values = {o["value"] for o in opts}
        assert "亚马逊" in values
        assert "Wayfair" in values

    def test_template_scope_filter(self, store: DictStore) -> None:
        # alert_level 非公开，仅库存/异常模板可见
        assert store.get_options("alert_level", template="inventory_alert")
        assert store.get_options("alert_level", template="daily_report") == []
        # platform 公开，任意模板可见
        assert store.get_options("platform", template="daily_report")

    def test_tree_hierarchy(self, store: DictStore) -> None:
        tree = store.get_subtree("platform")
        assert tree is not None
        assert tree["code"] == "platform"
        assert len(tree["children"]) >= 3

    def test_add_child_and_delete(self, store: DictStore) -> None:
        root = store.get_root_by_code("platform")
        assert root is not None
        child_id = store.add_node(
            code="ebay",
            label="eBay",
            value="eBay",
            parent_id=root["id"],
        )
        opts = store.get_options("platform")
        assert any(o["code"] == "ebay" for o in opts)
        assert store.delete_node(child_id)
        opts2 = store.get_options("platform")
        assert not any(o["code"] == "ebay" for o in opts2)

    def test_nested_multi_level(self, store: DictStore) -> None:
        root_id = store.add_node(
            code="region",
            label="区域",
            template_scope=[SCOPE_PUBLIC],
        )
        asia_id = store.add_node(
            code="asia", label="亚洲", parent_id=root_id, value="亚洲"
        )
        store.add_node(
            code="cn", label="中国", parent_id=asia_id, value="中国"
        )
        tree = store.get_subtree("region")
        assert tree is not None
        asia = tree["children"][0]
        assert asia["code"] == "asia"
        assert asia["children"][0]["code"] == "cn"
        flat = store.get_options("region")
        assert [o["code"] for o in flat] == ["asia", "cn"]
        assert flat[1]["depth"] == 2

    def test_duplicate_root_code_rejected(self, store: DictStore) -> None:
        with pytest.raises(ValueError, match="已存在"):
            store.add_node(code="platform", label="重复")

    def test_update_scope(self, store: DictStore) -> None:
        root = store.get_root_by_code("enable_status")
        assert root is not None
        store.update_node(
            root["id"],
            template_scope=["prompt_listing"],
        )
        updated = store.get_node(root["id"])
        assert updated is not None
        assert updated["template_scope"] == ["prompt_listing"]
        assert store.get_options("enable_status", template="prompt_listing")
        assert store.get_options("enable_status", template="inventory_alert") == []


class TestModuleApi:
    def test_module_wrappers(self, store: DictStore) -> None:
        assert list_dictionaries()
        assert get_tree("platform") is not None
        assert get_options("platform")
        root = store.get_root_by_code("platform")
        assert root is not None
        nid = add_node(
            code="tmp_item", label="临时", parent_id=root["id"], value="临时"
        )
        assert update_node(nid, label="临时2")
        assert delete_node(nid)


class TestHttpApi:
    def test_dict_endpoints(self, store: DictStore) -> None:
        # 让 API 用同一临时库
        from src.feishu.card_callback import app

        client = TestClient(app)
        r = client.get("/api/dict")
        assert r.status_code == 200
        assert any(i["code"] == "platform" for i in r.json()["items"])

        r2 = client.get("/api/dict/platform")
        assert r2.status_code == 200
        assert len(r2.json()["items"]) >= 3

        r3 = client.get("/api/dict/platform/tree")
        assert r3.status_code == 200
        assert r3.json()["tree"]["code"] == "platform"

        r4 = client.get("/api/dict/scopes")
        assert r4.status_code == 200
        assert any(s["key"] == SCOPE_PUBLIC for s in r4.json()["scopes"])

        r5 = client.get("/api/dict/alert_level", params={"template": "daily_report"})
        assert r5.status_code == 200
        assert r5.json()["items"] == []
