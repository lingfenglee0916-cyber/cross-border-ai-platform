"""系统配置 · 数据字典管理面板。

嵌入「系统配置」页的 Tab，支持：
- 树形多层级字典浏览
- 指定「使用模板范围」（默认公开）
- 增删改节点（含子项）

样式对齐 config_page / approval_page 的白底现代简约风格。
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.system_dict import (
    TEMPLATE_SCOPE_LABELS,
    add_node,
    delete_node,
    get_node,
    get_store,
    get_tree,
    list_dictionaries,
    update_node,
)
from src.system_dict.constants import SCOPE_PUBLIC, normalize_template_scope


class DictPage(QWidget):
    """数据字典管理：左树 + 右表单。"""

    def __init__(self) -> None:
        super().__init__()
        self._current_id: str | None = None
        self._init_ui()
        self.refresh_tree()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("数据字典")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #1a1a1a;")
        layout.addWidget(title)

        hint = QLabel(
            "维护全系统可复用的枚举/选项。支持父子多层级；"
            "「使用模板范围」控制哪些卡片或 Prompt 模板可读取该字典，默认公开。"
            "业务代码可通过 get_options(code) 或 HTTP /api/dict/{code} 调用。"
        )
        hint.setStyleSheet("color: #7f8c8d; font-size: 13px;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ---- 左侧树 ----
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        btn_row = QHBoxLayout()
        self.add_root_btn = QPushButton("➕ 新建字典")
        self.add_child_btn = QPushButton("➕ 新建子项")
        self.refresh_btn = QPushButton("🔄 刷新")
        self.delete_btn = QPushButton("🗑 删除")
        for btn in (
            self.add_root_btn,
            self.add_child_btn,
            self.refresh_btn,
            self.delete_btn,
        ):
            btn.setStyleSheet(self._btn_style())
        self.add_root_btn.clicked.connect(self._on_add_root)
        self.add_child_btn.clicked.connect(self._on_add_child)
        self.refresh_btn.clicked.connect(self.refresh_tree)
        self.delete_btn.clicked.connect(self._on_delete)
        btn_row.addWidget(self.add_root_btn)
        btn_row.addWidget(self.add_child_btn)
        btn_row.addWidget(self.refresh_btn)
        btn_row.addWidget(self.delete_btn)
        left_layout.addLayout(btn_row)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["名称", "编码", "范围"])
        self.tree.setColumnWidth(0, 180)
        self.tree.setColumnWidth(1, 120)
        self.tree.setStyleSheet(
            "QTreeWidget { border: 1px solid #e0e0e0; border-radius: 6px; "
            "background: white; }"
        )
        self.tree.itemSelectionChanged.connect(self._on_select)
        left_layout.addWidget(self.tree)
        splitter.addWidget(left)

        # ---- 右侧表单 ----
        right = QGroupBox("节点详情")
        right.setStyleSheet(
            """
            QGroupBox {
                font-size: 14px; font-weight: bold; color: #2c3e50;
                border: 1px solid #e0e0e0; border-radius: 8px;
                margin-top: 8px; padding-top: 14px; background: white;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
            """
        )
        form = QFormLayout(right)
        form.setSpacing(10)

        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText("如 platform / amazon")
        form.addRow("编码 code *", self.code_input)

        self.label_input = QLineEdit()
        self.label_input.setPlaceholderText("显示名称")
        form.addRow("名称 label *", self.label_input)

        self.value_input = QLineEdit()
        self.value_input.setPlaceholderText("业务取值，默认与名称相同")
        form.addRow("取值 value", self.value_input)

        self.sort_input = QSpinBox()
        self.sort_input.setRange(0, 9999)
        form.addRow("排序", self.sort_input)

        self.enabled_check = QCheckBox("启用")
        self.enabled_check.setChecked(True)
        form.addRow("状态", self.enabled_check)

        scope_label = QLabel("使用模板范围（默认公开；可多选）")
        scope_label.setStyleSheet("font-weight: 500; color: #2c3e50;")
        form.addRow(scope_label)
        self.scope_list = QListWidget()
        self.scope_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self.scope_list.setMaximumHeight(160)
        for key, label in TEMPLATE_SCOPE_LABELS.items():
            item = QListWidgetItem(f"{label} ({key})")
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.scope_list.addItem(item)
        form.addRow(self.scope_list)

        self.remark_input = QTextEdit()
        self.remark_input.setPlaceholderText("备注说明")
        self.remark_input.setMaximumHeight(80)
        form.addRow("备注", self.remark_input)

        self.save_btn = QPushButton("💾 保存修改")
        self.save_btn.setStyleSheet(
            "QPushButton { background: #3498db; color: white; border: none; "
            "padding: 8px 20px; border-radius: 6px; font-weight: bold; }"
            "QPushButton:hover { background: #2980b9; }"
        )
        self.save_btn.clicked.connect(self._on_save)
        form.addRow(self.save_btn)

        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter, stretch=1)

    @staticmethod
    def _btn_style() -> str:
        return (
            "QPushButton { background: #ecf0f1; color: #2c3e50; border: none; "
            "padding: 6px 10px; border-radius: 4px; }"
            "QPushButton:hover { background: #d5dbdb; }"
        )

    def _scope_text(self, scope: list[str]) -> str:
        if SCOPE_PUBLIC in scope or not scope:
            return "公开"
        return ",".join(TEMPLATE_SCOPE_LABELS.get(s, s) for s in scope)

    def refresh_tree(self) -> None:
        """重新加载整棵森林。"""
        # 确保 store 已初始化（种子数据）
        get_store()
        self.tree.clear()
        self._current_id = None
        for root in list_dictionaries(enabled_only=False):
            tree = get_tree(root["code"], enabled_only=False)
            if tree is None:
                continue
            item = self._make_item(tree)
            self.tree.addTopLevelItem(item)
            self._fill_children(item, tree.get("children") or [])
        self.tree.expandToDepth(0)

    def _make_item(self, node: dict) -> QTreeWidgetItem:
        item = QTreeWidgetItem(
            [
                node["label"],
                node["code"],
                self._scope_text(node.get("template_scope") or []),
            ]
        )
        item.setData(0, Qt.ItemDataRole.UserRole, node["id"])
        if not node.get("enabled", True):
            item.setForeground(0, Qt.GlobalColor.gray)
        return item

    def _fill_children(self, parent_item: QTreeWidgetItem, children: list) -> None:
        for child in children:
            child_item = self._make_item(child)
            parent_item.addChild(child_item)
            self._fill_children(child_item, child.get("children") or [])

    def _selected_id(self) -> str | None:
        items = self.tree.selectedItems()
        if not items:
            return None
        return items[0].data(0, Qt.ItemDataRole.UserRole)

    def _on_select(self) -> None:
        node_id = self._selected_id()
        self._current_id = node_id
        if not node_id:
            return
        node = get_node(node_id)
        if not node:
            return
        self.code_input.setText(node["code"])
        self.label_input.setText(node["label"])
        self.value_input.setText(node.get("value") or "")
        self.sort_input.setValue(int(node.get("sort_order") or 0))
        self.enabled_check.setChecked(bool(node.get("enabled", True)))
        self.remark_input.setPlainText(node.get("remark") or "")
        scope = set(node.get("template_scope") or [SCOPE_PUBLIC])
        for i in range(self.scope_list.count()):
            item = self.scope_list.item(i)
            key = item.data(Qt.ItemDataRole.UserRole)
            item.setSelected(key in scope)

    def _read_scope(self) -> list[str]:
        selected = []
        for i in range(self.scope_list.count()):
            item = self.scope_list.item(i)
            if item.isSelected():
                selected.append(item.data(Qt.ItemDataRole.UserRole))
        return normalize_template_scope(selected)

    def _on_add_root(self) -> None:
        try:
            node_id = add_node(
                code=f"dict_{self.tree.topLevelItemCount() + 1}",
                label="新建字典",
                parent_id=None,
                template_scope=[SCOPE_PUBLIC],
            )
        except ValueError as e:
            QMessageBox.warning(self, "无法创建", str(e))
            return
        self.refresh_tree()
        self._select_by_id(node_id)

    def _on_add_child(self) -> None:
        parent_id = self._selected_id()
        if not parent_id:
            QMessageBox.information(self, "提示", "请先在左侧选中父节点。")
            return
        parent = get_node(parent_id)
        if parent is None:
            return
        try:
            node_id = add_node(
                code=f"item_{parent['code']}_new",
                label="新建子项",
                parent_id=parent_id,
                template_scope=parent.get("template_scope"),
            )
        except ValueError as e:
            # code 冲突时自动加后缀重试一次
            try:
                node_id = add_node(
                    code=f"item_{parent['code']}_{self.tree.selectedItems()[0].childCount() + 1}",
                    label="新建子项",
                    parent_id=parent_id,
                    template_scope=parent.get("template_scope"),
                )
            except ValueError as e2:
                QMessageBox.warning(self, "无法创建", str(e2) if e2 else str(e))
                return
        self.refresh_tree()
        self._select_by_id(node_id)

    def _on_save(self) -> None:
        if not self._current_id:
            QMessageBox.information(self, "提示", "请先选中要编辑的节点。")
            return
        try:
            ok = update_node(
                self._current_id,
                code=self.code_input.text().strip(),
                label=self.label_input.text().strip(),
                value=self.value_input.text().strip(),
                sort_order=self.sort_input.value(),
                enabled=self.enabled_check.isChecked(),
                template_scope=self._read_scope(),
                remark=self.remark_input.toPlainText().strip(),
            )
        except ValueError as e:
            QMessageBox.warning(self, "保存失败", str(e))
            return
        if not ok:
            QMessageBox.warning(self, "保存失败", "节点不存在。")
            return
        QMessageBox.information(self, "成功", "字典节点已保存。")
        current = self._current_id
        self.refresh_tree()
        self._select_by_id(current)

    def _on_delete(self) -> None:
        node_id = self._selected_id()
        if not node_id:
            QMessageBox.information(self, "提示", "请先选中要删除的节点。")
            return
        node = get_node(node_id)
        if node is None:
            return
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除「{node['label']}」及其全部子项吗？此操作不可恢复。",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        delete_node(node_id)
        self.refresh_tree()

    def _select_by_id(self, node_id: str | None) -> None:
        if not node_id:
            return

        def walk(item: QTreeWidgetItem) -> bool:
            if item.data(0, Qt.ItemDataRole.UserRole) == node_id:
                self.tree.setCurrentItem(item)
                return True
            for i in range(item.childCount()):
                if walk(item.child(i)):
                    return True
            return False

        for i in range(self.tree.topLevelItemCount()):
            if walk(self.tree.topLevelItem(i)):
                return
