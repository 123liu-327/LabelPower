import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMainWindow

from labelpaw.data.annotation_status import STATUS_ANNOTATED, STATUS_INVALID, STATUS_UNMARKED
from ui.file_status_delegate import (
    ANNOTATION_COUNT_ROLE,
    FILE_PATH_ROLE,
    STATUS_ROLE,
    FileStatusDelegate,
    apply_file_status_filter,
)
from ui.main_window import Ui_MainWindow
from ui.theme import DARK_THEME, LIGHT_THEME


class StatusWindow(QMainWindow, Ui_MainWindow):
    def __init__(self):
        super().__init__()
        self.setupUi(self)
        self.listFiles.setItemDelegate(FileStatusDelegate(self.listFiles))


class FileStatusUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = StatusWindow()
        from PySide6.QtWidgets import QListWidgetItem
        for index, status in enumerate((STATUS_ANNOTATED, STATUS_UNMARKED, STATUS_INVALID)):
            item = QListWidgetItem(f"C:/dataset/image_{index}.jpg")
            item.setData(FILE_PATH_ROLE, item.text())
            item.setData(STATUS_ROLE, status)
            item.setData(ANNOTATION_COUNT_ROLE, 2 if status == STATUS_ANNOTATED else 0)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            self.window.listFiles.addItem(item)

    def tearDown(self):
        self.window.close()

    def test_filter_hides_and_unchecks_nonmatching_items(self):
        self.window.fileStatusFilter.setCurrentIndex(self.window.fileStatusFilter.findData("marked"))
        visible = apply_file_status_filter(self.window.listFiles, "marked")
        self.assertEqual(len(visible), 1)
        self.assertEqual(visible[0].data(STATUS_ROLE), STATUS_ANNOTATED)
        self.assertTrue(all(
            self.window.listFiles.item(index).checkState() == Qt.Unchecked
            for index in (1, 2)
        ))

        self.window.fileStatusFilter.setCurrentIndex(self.window.fileStatusFilter.findData("unmarked"))
        visible = apply_file_status_filter(self.window.listFiles, "unmarked")
        self.assertEqual(len(visible), 2)

    def test_light_and_dark_render_and_class_group_controls_coexist(self):
        self.assertIsNotNone(self.window.classListWidget)
        self.assertIsNotNone(self.window.btnOpenClassGroupLibrary)
        self.assertFalse(hasattr(self.window, "classGroupCombo"))
        self.assertIsNotNone(self.window.btnClearCurrentAnnotations)
        self.assertIsNotNone(self.window.btnDeleteCheckedAnnotations)
        self.assertEqual(
            self.window.actionClearCurrentAnnotations.shortcut().toString(),
            "Ctrl+Shift+Del",
        )
        self.window.resize(900, 700)
        for theme in (LIGHT_THEME, DARK_THEME):
            self.window.setStyleSheet(theme)
            self.window.show()
            self.app.processEvents()
            pixmap = self.window.grab()
            self.assertFalse(pixmap.isNull())

    def test_project_class_row_exposes_delete_request(self):
        requested = []
        self.window.classListWidget.class_deleted.connect(requested.append)
        self.window.classListWidget.add_class("cat")
        item = self.window.classListWidget.treeWidget.topLevelItem(0)
        row = self.window.classListWidget.treeWidget.itemWidget(item, 0)

        self.assertIsNotNone(row.btnDeleteClass)
        row.btnDeleteClass.click()
        self.assertEqual(requested, ["cat"])


if __name__ == "__main__":
    unittest.main()
