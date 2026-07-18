import copy

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QColorDialog,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ui.class_list_widget import get_palette_color


def _color_icon(color):
    pixmap = QPixmap(14, 14)
    pixmap.fill(Qt.transparent)
    from PySide6.QtGui import QPainter, QPen, QBrush

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QPen(color.darker(125), 1))
    painter.setBrush(QBrush(color))
    painter.drawEllipse(1, 1, 12, 12)
    painter.end()
    return QIcon(pixmap)


class NewClassGroupDialog(QDialog):
    def __init__(self, can_copy_project, is_dark=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("新建全局类别组")
        self.setModal(True)
        self.setFixedSize(420, 250)
        self.is_dark = is_dark

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        title = QLabel("创建类别组")
        title.setObjectName("newGroupTitle")
        subtitle = QLabel("类别组可跨项目复用，应用时会覆盖项目类别顺序。")
        subtitle.setObjectName("mutedText")
        subtitle.setWordWrap(True)
        self.nameEdit = QLineEdit()
        self.nameEdit.setPlaceholderText("输入唯一的组名")
        self.nameEdit.setObjectName("libraryInput")

        self.copyProjectRadio = QRadioButton("复制当前项目的类别、顺序和颜色")
        self.blankRadio = QRadioButton("创建空白组，稍后手动添加类别")
        self.copyProjectRadio.setEnabled(can_copy_project)
        (self.copyProjectRadio if can_copy_project else self.blankRadio).setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.copyProjectRadio)
        group.addButton(self.blankRadio)

        button_row = QHBoxLayout()
        button_row.addStretch()
        cancel = QPushButton("取消")
        cancel.setObjectName("secondaryButton")
        create = QPushButton("创建")
        create.setObjectName("primaryButton")
        cancel.clicked.connect(self.reject)
        create.clicked.connect(self._accept_if_valid)
        button_row.addWidget(cancel)
        button_row.addWidget(create)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.nameEdit)
        layout.addWidget(self.copyProjectRadio)
        layout.addWidget(self.blankRadio)
        layout.addStretch()
        layout.addLayout(button_row)
        self.setStyleSheet(ClassGroupLibraryDialog.dialog_stylesheet(is_dark))
        self.nameEdit.setFocus()

    def _accept_if_valid(self):
        if not self.nameEdit.text().strip():
            self.nameEdit.setFocus()
            return
        self.accept()

    @property
    def group_name(self):
        return self.nameEdit.text().strip()

    @property
    def copy_project(self):
        return self.copyProjectRadio.isChecked()


class ClassGroupLibraryDialog(QDialog):
    """Draft-based editor for the user-wide class group library."""

    def __init__(
        self,
        groups,
        project_classes=None,
        project_colors=None,
        selected_name="",
        has_project=False,
        is_dark=False,
        parent=None,
    ):
        super().__init__(parent)
        self.groups = copy.deepcopy(groups or {})
        self.project_classes = list(project_classes or [])
        self.project_colors = {
            name: color.name() if isinstance(color, QColor) else str(color)
            for name, color in (project_colors or {}).items()
        }
        self.has_project = has_project
        self.is_dark = is_dark
        self.apply_requested = False
        self.selected_group_name = ""
        self._loading_editor = False
        self._build_ui()
        self.setStyleSheet(self.dialog_stylesheet(is_dark))
        self._refresh_group_list(selected_name)

    def _build_ui(self):
        self.setWindowTitle("全局类别组库")
        self.resize(760, 520)
        self.setMinimumSize(680, 460)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(0)
        card = QFrame()
        card.setObjectName("libraryCard")
        outer.addWidget(card)

        root = QVBoxLayout(card)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("全局类别组库")
        title.setObjectName("libraryTitle")
        subtitle = QLabel("集中管理可跨项目复用的类别、颜色与 YOLO ID 顺序")
        subtitle.setObjectName("mutedText")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        root.addLayout(header)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(8)
        root.addWidget(splitter, 1)

        left = QFrame()
        left.setObjectName("libraryPane")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(14, 14, 14, 14)
        left_layout.setSpacing(10)
        left_header = QHBoxLayout()
        left_title = QLabel("类别组")
        left_title.setObjectName("paneTitle")
        self.btnNewGroup = QPushButton("+")
        self.btnNewGroup.setObjectName("smallPlusButton")
        self.btnNewGroup.setFixedSize(30, 30)
        self.btnNewGroup.setToolTip("新建全局类别组")
        left_header.addWidget(left_title)
        left_header.addStretch()
        left_header.addWidget(self.btnNewGroup)
        self.searchEdit = QLineEdit()
        self.searchEdit.setObjectName("libraryInput")
        self.searchEdit.setPlaceholderText("搜索类别组...")
        self.searchEdit.setClearButtonEnabled(True)
        self.groupList = QListWidget()
        self.groupList.setObjectName("groupLibraryList")
        self.groupList.setSpacing(3)
        left_layout.addLayout(left_header)
        left_layout.addWidget(self.searchEdit)
        left_layout.addWidget(self.groupList, 1)

        right = QFrame()
        right.setObjectName("libraryPane")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(16, 14, 16, 14)
        right_layout.setSpacing(10)
        detail_header = QHBoxLayout()
        detail_title = QLabel("组内容")
        detail_title.setObjectName("paneTitle")
        self.groupCountLabel = QLabel("0 个类别")
        self.groupCountLabel.setObjectName("countPill")
        detail_header.addWidget(detail_title)
        detail_header.addStretch()
        detail_header.addWidget(self.groupCountLabel)
        self.groupNameEdit = QLineEdit()
        self.groupNameEdit.setObjectName("libraryInput")
        self.groupNameEdit.setPlaceholderText("类别组名称")

        category_toolbar = QHBoxLayout()
        self.btnAddCategory = QPushButton("+ 添加类别")
        self.btnAddCategory.setObjectName("outlineBlueButton")
        self.btnChangeColor = QPushButton("修改颜色")
        self.btnChangeColor.setObjectName("secondaryButton")
        self.btnDeleteCategory = QPushButton("删除类别")
        self.btnDeleteCategory.setObjectName("dangerGhostButton")
        category_toolbar.addWidget(self.btnAddCategory)
        category_toolbar.addWidget(self.btnChangeColor)
        category_toolbar.addStretch()
        category_toolbar.addWidget(self.btnDeleteCategory)

        self.categoryList = QListWidget()
        self.categoryList.setObjectName("categoryLibraryList")
        self.categoryList.setDragDropMode(QAbstractItemView.InternalMove)
        self.categoryList.setDefaultDropAction(Qt.MoveAction)
        self.categoryList.setSelectionMode(QAbstractItemView.SingleSelection)
        self.categoryList.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
        )
        self.categoryList.setSpacing(3)
        hint = QLabel("拖拽调整顺序 · 双击名称编辑 · 顺序即 YOLO 类别 ID")
        hint.setObjectName("mutedText")

        self.emptyHint = QLabel("选择或新建一个类别组")
        self.emptyHint.setObjectName("emptyLibraryHint")
        self.emptyHint.setAlignment(Qt.AlignCenter)

        right_layout.addLayout(detail_header)
        right_layout.addWidget(self.groupNameEdit)
        right_layout.addLayout(category_toolbar)
        right_layout.addWidget(self.categoryList, 1)
        right_layout.addWidget(hint)
        right_layout.addWidget(self.emptyHint, 1)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([250, 470])

        footer = QHBoxLayout()
        self.btnDeleteGroup = QPushButton("删除组")
        self.btnDeleteGroup.setObjectName("dangerButton")
        self.btnCancel = QPushButton("取消")
        self.btnCancel.setObjectName("secondaryButton")
        self.btnSave = QPushButton("保存更改")
        self.btnSave.setObjectName("outlineBlueButton")
        self.btnApply = QPushButton("应用到项目" if self.has_project else "用于下次项目")
        self.btnApply.setObjectName("primaryButton")
        footer.addWidget(self.btnDeleteGroup)
        footer.addStretch()
        footer.addWidget(self.btnCancel)
        footer.addWidget(self.btnSave)
        footer.addWidget(self.btnApply)
        root.addLayout(footer)

        self.btnNewGroup.clicked.connect(self._open_new_group_dialog)
        self.searchEdit.textChanged.connect(self._filter_groups)
        self.groupList.currentItemChanged.connect(self._on_group_selected)
        self.groupNameEdit.editingFinished.connect(self._rename_from_editor)
        self.btnAddCategory.clicked.connect(lambda: self.add_category())
        self.btnDeleteCategory.clicked.connect(self.delete_selected_category)
        self.btnChangeColor.clicked.connect(self.change_selected_color)
        self.categoryList.itemChanged.connect(self._on_category_renamed)
        self.categoryList.model().rowsMoved.connect(self._sync_category_order)
        self.categoryList.itemSelectionChanged.connect(self._update_action_states)
        self.btnDeleteGroup.clicked.connect(lambda: self.delete_current_group(confirm=True))
        self.btnCancel.clicked.connect(self.reject)
        self.btnSave.clicked.connect(self.accept_save)
        self.btnApply.clicked.connect(self.accept_apply)

    @staticmethod
    def dialog_stylesheet(is_dark):
        bg = "#0F172A" if is_dark else "#F8FAFC"
        card = "#111827" if is_dark else "#FFFFFF"
        pane = "#0B1220" if is_dark else "#F8FAFC"
        text = "#E5E7EB" if is_dark else "#0F172A"
        muted = "#94A3B8" if is_dark else "#64748B"
        border = "#334155" if is_dark else "#DCE7F5"
        input_bg = "#111827" if is_dark else "#FFFFFF"
        selected = "#172554" if is_dark else "#DBEAFE"
        return f"""
        QDialog {{ background: {bg}; color: {text}; }}
        #libraryCard {{ background: {card}; border: 2px solid #3B82F6; border-radius: 14px; }}
        #libraryPane {{ background: {pane}; border: 1px solid {border}; border-radius: 10px; }}
        QLabel {{ color: {text}; background: transparent; }}
        #libraryTitle {{ font-size: 20px; font-weight: 700; color: {text}; }}
        #newGroupTitle {{ font-size: 18px; font-weight: 700; color: {text}; }}
        #paneTitle {{ font-size: 14px; font-weight: 700; color: {text}; }}
        #mutedText {{ color: {muted}; font-size: 11px; }}
        #countPill {{ color: #2563EB; background: rgba(59, 130, 246, 0.12); border-radius: 9px; padding: 3px 8px; }}
        #emptyLibraryHint {{ color: {muted}; font-size: 14px; }}
        #libraryInput {{ background: {input_bg}; color: {text}; border: 1px solid {border}; border-radius: 7px; padding: 7px 9px; }}
        #libraryInput:focus {{ border: 1px solid #3B82F6; }}
        QListWidget {{ background: transparent; color: {text}; border: none; outline: none; }}
        QListWidget::item {{ border: 1px solid transparent; border-radius: 7px; padding: 8px; }}
        QListWidget::item:hover {{ background: rgba(59, 130, 246, 0.08); border-color: rgba(59, 130, 246, 0.3); }}
        QListWidget::item:selected {{ background: {selected}; border-color: #3B82F6; color: {text}; }}
        QPushButton {{ min-height: 28px; border-radius: 7px; padding: 3px 12px; font-weight: 600; }}
        #smallPlusButton {{ min-width: 28px; max-width: 28px; padding: 0; color: #2563EB; background: transparent; border: 1px solid #3B82F6; font-size: 20px; }}
        #smallPlusButton:hover {{ color: white; background: #3B82F6; }}
        #primaryButton {{ color: white; background: #2563EB; border: 1px solid #2563EB; }}
        #primaryButton:hover {{ background: #1D4ED8; border-color: #1D4ED8; }}
        #outlineBlueButton {{ color: #2563EB; background: transparent; border: 1px solid #3B82F6; }}
        #outlineBlueButton:hover {{ color: white; background: #3B82F6; }}
        #secondaryButton {{ color: {text}; background: transparent; border: 1px solid {border}; }}
        #secondaryButton:hover {{ border-color: #3B82F6; background: rgba(59, 130, 246, 0.08); }}
        #dangerButton {{ color: white; background: #DC2626; border: 1px solid #DC2626; }}
        #dangerButton:hover {{ background: #B91C1C; }}
        #dangerGhostButton {{ color: #EF4444; background: transparent; border: 1px solid rgba(239, 68, 68, 0.5); }}
        #dangerGhostButton:hover {{ color: white; background: #DC2626; }}
        QPushButton:disabled {{ color: {muted}; background: transparent; border-color: {border}; }}
        QRadioButton {{ color: {text}; spacing: 8px; }}
        QSplitter::handle {{ background: transparent; }}
        """

    def _refresh_group_list(self, selected_name=""):
        self.groupList.blockSignals(True)
        self.groupList.clear()
        for name, group in self.groups.items():
            item = QListWidgetItem(f"{name}\n{len(group.get('classes', []))} 个类别")
            item.setData(Qt.UserRole, name)
            item.setSizeHint(QSize(0, 52))
            self.groupList.addItem(item)
        self.groupList.blockSignals(False)
        target = self._find_group_item(selected_name)
        if target is None and self.groupList.count():
            target = self.groupList.item(0)
        self.groupList.setCurrentItem(target)
        if target is None:
            self._load_group("")
        self._filter_groups(self.searchEdit.text())

    def _find_group_item(self, name):
        for index in range(self.groupList.count()):
            item = self.groupList.item(index)
            if item.data(Qt.UserRole) == name:
                return item
        return None

    def _filter_groups(self, text):
        keyword = text.strip().lower()
        for index in range(self.groupList.count()):
            item = self.groupList.item(index)
            item.setHidden(bool(keyword and keyword not in item.data(Qt.UserRole).lower()))

    def _on_group_selected(self, current, _previous):
        self._load_group(current.data(Qt.UserRole) if current else "")

    def _load_group(self, name):
        self.selected_group_name = name if name in self.groups else ""
        self._loading_editor = True
        self.groupNameEdit.setText(self.selected_group_name)
        self.categoryList.clear()
        if self.selected_group_name:
            group = self.groups[self.selected_group_name]
            for class_name in group.get("classes", []):
                self._append_category_item(class_name, group.get("colors", {}).get(class_name))
        self._loading_editor = False
        has_group = bool(self.selected_group_name)
        self.groupNameEdit.setVisible(has_group)
        self.categoryList.setVisible(has_group)
        self.btnAddCategory.setVisible(has_group)
        self.btnChangeColor.setVisible(has_group)
        self.btnDeleteCategory.setVisible(has_group)
        self.emptyHint.setVisible(not has_group)
        self._update_action_states()

    def _append_category_item(self, name, color=None):
        qcolor = QColor(color or "")
        if not qcolor.isValid():
            qcolor = get_palette_color(self.categoryList.count())
        item = QListWidgetItem(_color_icon(qcolor), name)
        item.setData(Qt.UserRole, name)
        item.setData(Qt.UserRole + 1, qcolor.name())
        item.setFlags(item.flags() | Qt.ItemIsEditable | Qt.ItemIsDragEnabled)
        item.setSizeHint(QSize(0, 38))
        self.categoryList.addItem(item)

    def _update_action_states(self):
        has_group = self.selected_group_name in self.groups
        has_category = self.categoryList.currentItem() is not None
        class_count = len(self.groups.get(self.selected_group_name, {}).get("classes", []))
        self.groupCountLabel.setText(f"{class_count} 个类别")
        self.btnDeleteGroup.setEnabled(has_group)
        self.btnAddCategory.setEnabled(has_group)
        self.btnDeleteCategory.setEnabled(has_category)
        self.btnChangeColor.setEnabled(has_category)
        self.btnApply.setEnabled(has_group and class_count > 0)

    def _open_new_group_dialog(self):
        dialog = NewClassGroupDialog(bool(self.project_classes), self.is_dark, self)
        if dialog.exec() != QDialog.Accepted:
            return
        if not self.create_group(dialog.group_name, dialog.copy_project):
            QMessageBox.warning(self, "无法创建", "组名不能为空或已存在。")

    def create_group(self, name, copy_project=False):
        name = str(name).strip()
        if not name or name in self.groups:
            return False
        classes = list(self.project_classes) if copy_project else []
        colors = {}
        for index, class_name in enumerate(classes):
            qcolor = QColor(self.project_colors.get(class_name, ""))
            if not qcolor.isValid():
                qcolor = get_palette_color(index)
            colors[class_name] = qcolor.name()
        self.groups[name] = {"classes": classes, "colors": colors}
        self._refresh_group_list(name)
        return True

    def rename_current_group(self, new_name):
        old_name = self.selected_group_name
        new_name = str(new_name).strip()
        if not old_name or not new_name or (new_name != old_name and new_name in self.groups):
            return False
        if new_name == old_name:
            return True
        rebuilt = {}
        for name, group in self.groups.items():
            rebuilt[new_name if name == old_name else name] = group
        self.groups = rebuilt
        self.selected_group_name = new_name
        self._refresh_group_list(new_name)
        return True

    def _rename_from_editor(self):
        if self._loading_editor or not self.selected_group_name:
            return
        requested = self.groupNameEdit.text().strip()
        if not self.rename_current_group(requested):
            QMessageBox.warning(self, "名称无效", "组名不能为空，也不能与现有组重名。")
            self.groupNameEdit.setText(self.selected_group_name)

    def add_category(self, name=None, color=None):
        if self.selected_group_name not in self.groups:
            return False
        group = self.groups[self.selected_group_name]
        if name is None:
            base = "新类别"
            number = 1
            name = base
            while name in group["classes"]:
                number += 1
                name = f"{base}{number}"
        name = str(name).strip()
        if not name or name in group["classes"]:
            return False
        qcolor = QColor(color or "")
        if not qcolor.isValid():
            qcolor = get_palette_color(len(group["classes"]))
        group["classes"].append(name)
        group.setdefault("colors", {})[name] = qcolor.name()
        self._loading_editor = True
        self._append_category_item(name, qcolor.name())
        self._loading_editor = False
        self.categoryList.setCurrentRow(self.categoryList.count() - 1)
        self.categoryList.editItem(self.categoryList.currentItem())
        self._update_group_list_caption()
        self._update_action_states()
        return True

    def rename_category(self, row, new_name):
        if self.selected_group_name not in self.groups or row < 0:
            return False
        group = self.groups[self.selected_group_name]
        if row >= len(group["classes"]):
            return False
        old_name = group["classes"][row]
        new_name = str(new_name).strip()
        if not new_name or (new_name != old_name and new_name in group["classes"]):
            return False
        group["classes"][row] = new_name
        color = group.setdefault("colors", {}).pop(old_name, get_palette_color(row).name())
        group["colors"][new_name] = color
        item = self.categoryList.item(row)
        if item is not None and item.text() != new_name:
            self._loading_editor = True
            item.setText(new_name)
            item.setData(Qt.UserRole, new_name)
            self._loading_editor = False
        return True

    def _on_category_renamed(self, item):
        if self._loading_editor or self.selected_group_name not in self.groups:
            return
        row = self.categoryList.row(item)
        old_name = item.data(Qt.UserRole)
        requested = item.text().strip()
        if not self.rename_category(row, requested):
            QMessageBox.warning(self, "名称无效", "类别名不能为空，也不能在同一组内重复。")
            self._loading_editor = True
            item.setText(old_name)
            self._loading_editor = False
            return
        item.setData(Qt.UserRole, requested)

    def delete_selected_category(self):
        row = self.categoryList.currentRow()
        if row < 0 or self.selected_group_name not in self.groups:
            return False
        group = self.groups[self.selected_group_name]
        name = group["classes"].pop(row)
        group.setdefault("colors", {}).pop(name, None)
        self._loading_editor = True
        self.categoryList.takeItem(row)
        self._loading_editor = False
        self._update_group_list_caption()
        self._update_action_states()
        return True

    def change_selected_color(self, color=None):
        item = self.categoryList.currentItem()
        if item is None or self.selected_group_name not in self.groups:
            return False
        current = QColor(item.data(Qt.UserRole + 1))
        qcolor = QColor(color) if color is not None else QColorDialog.getColor(current, self, "选择类别颜色")
        if not qcolor.isValid():
            return False
        name = item.text().strip()
        self.groups[self.selected_group_name].setdefault("colors", {})[name] = qcolor.name()
        item.setData(Qt.UserRole + 1, qcolor.name())
        item.setIcon(_color_icon(qcolor))
        return True

    def _sync_category_order(self, *_args):
        if self._loading_editor or self.selected_group_name not in self.groups:
            return
        self.groups[self.selected_group_name]["classes"] = [
            self.categoryList.item(index).text().strip()
            for index in range(self.categoryList.count())
        ]

    def move_category(self, source_row, target_row):
        if self.selected_group_name not in self.groups:
            return False
        classes = self.groups[self.selected_group_name]["classes"]
        if source_row < 0 or source_row >= len(classes) or target_row < 0 or target_row >= len(classes):
            return False
        name = classes.pop(source_row)
        classes.insert(target_row, name)
        self._load_group(self.selected_group_name)
        self.categoryList.setCurrentRow(target_row)
        return True

    def _update_group_list_caption(self):
        item = self._find_group_item(self.selected_group_name)
        if item is not None:
            count = len(self.groups[self.selected_group_name].get("classes", []))
            item.setText(f"{self.selected_group_name}\n{count} 个类别")

    def delete_current_group(self, confirm=True):
        name = self.selected_group_name
        if name not in self.groups:
            return False
        if confirm:
            reply = QMessageBox.question(
                self,
                "删除全局类别组",
                f"确定从全局组库删除“{name}”吗？\n当前项目的 classes.txt 不会被修改。",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return False
        del self.groups[name]
        self._refresh_group_list()
        return True

    def validate_draft(self):
        names = list(self.groups)
        if any(not str(name).strip() for name in names) or len(names) != len(set(names)):
            return False, "组名不能为空或重复。"
        for group_name, group in self.groups.items():
            classes = [str(name).strip() for name in group.get("classes", [])]
            if any(not name for name in classes) or len(classes) != len(set(classes)):
                return False, f"类别组“{group_name}”包含空名称或重复类别。"
        return True, ""

    def accept_save(self):
        valid, reason = self.validate_draft()
        if not valid:
            QMessageBox.warning(self, "无法保存", reason)
            return
        self.apply_requested = False
        self.accept()

    def accept_apply(self):
        valid, reason = self.validate_draft()
        if not valid:
            QMessageBox.warning(self, "无法应用", reason)
            return
        group = self.groups.get(self.selected_group_name, {})
        if not group.get("classes"):
            QMessageBox.warning(self, "无法应用", "空白类别组不能应用到项目。")
            return
        self.apply_requested = True
        self.accept()

    def result_groups(self):
        return copy.deepcopy(self.groups)
