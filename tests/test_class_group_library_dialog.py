import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QDialog

from ui.class_group_library_dialog import ClassGroupLibraryDialog, NewClassGroupDialog


class ClassGroupLibraryDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _dialog(self, groups=None, is_dark=False, selected_name=""):
        return ClassGroupLibraryDialog(
            groups=groups or {},
            project_classes=["cat", "dog"],
            project_colors={"cat": QColor("#112233"), "dog": QColor("#445566")},
            selected_name=selected_name,
            has_project=True,
            is_dark=is_dark,
        )

    def test_create_blank_and_copy_project_groups(self):
        dialog = self._dialog()
        self.assertTrue(dialog.create_group("blank", copy_project=False))
        self.assertEqual(dialog.groups["blank"], {"classes": [], "colors": {}})
        self.assertFalse(dialog.btnApply.isEnabled())

        self.assertTrue(dialog.create_group("animals", copy_project=True))
        self.assertEqual(dialog.groups["animals"]["classes"], ["cat", "dog"])
        self.assertEqual(dialog.groups["animals"]["colors"]["cat"], "#112233")
        self.assertTrue(dialog.btnApply.isEnabled())
        self.assertFalse(dialog.create_group("animals", copy_project=False))
        dialog.close()

    def test_edit_rename_color_reorder_and_delete_category(self):
        groups = {
            "animals": {
                "classes": ["cat", "dog"],
                "colors": {"cat": "#111111", "dog": "#222222"},
            }
        }
        dialog = self._dialog(groups, selected_name="animals")

        self.assertTrue(dialog.rename_current_group("pets"))
        self.assertTrue(dialog.add_category("bird", "#abcdef"))
        self.assertTrue(dialog.rename_category(2, "parrot"))
        self.assertTrue(dialog.change_selected_color("#123456"))
        self.assertTrue(dialog.move_category(2, 0))
        self.assertEqual(dialog.groups["pets"]["classes"], ["parrot", "cat", "dog"])
        self.assertEqual(dialog.groups["pets"]["colors"]["parrot"], "#123456")

        dialog.categoryList.setCurrentRow(1)
        self.assertTrue(dialog.delete_selected_category())
        self.assertEqual(dialog.groups["pets"]["classes"], ["parrot", "dog"])
        dialog.close()

    def test_duplicate_and_empty_names_are_rejected(self):
        groups = {
            "one": {"classes": ["cat"], "colors": {"cat": "#111111"}},
            "two": {"classes": [], "colors": {}},
        }
        dialog = self._dialog(groups, selected_name="one")
        self.assertFalse(dialog.rename_current_group("two"))
        self.assertFalse(dialog.rename_current_group(""))
        self.assertFalse(dialog.add_category("cat"))
        self.assertFalse(dialog.rename_category(0, ""))
        dialog.close()

    def test_cancel_does_not_mutate_input_and_apply_returns_draft(self):
        original = {
            "animals": {"classes": ["cat"], "colors": {"cat": "#111111"}}
        }
        cancelled = self._dialog(original, selected_name="animals")
        cancelled.add_category("dog", "#222222")
        cancelled.reject()
        self.assertEqual(original["animals"]["classes"], ["cat"])

        applied = self._dialog(original, selected_name="animals")
        applied.add_category("dog", "#222222")
        applied.accept_apply()
        self.assertEqual(applied.result(), QDialog.Accepted)
        self.assertTrue(applied.apply_requested)
        self.assertEqual(applied.result_groups()["animals"]["classes"], ["cat", "dog"])

    def test_delete_group_is_draft_only_until_caller_persists(self):
        original = {
            "animals": {"classes": ["cat"], "colors": {"cat": "#111111"}}
        }
        dialog = self._dialog(original, selected_name="animals")
        self.assertTrue(dialog.delete_current_group(confirm=False))
        self.assertNotIn("animals", dialog.groups)
        self.assertIn("animals", original)
        dialog.close()

    def test_light_and_dark_dialog_render(self):
        groups = {
            "animals": {
                "classes": ["cat", "dog"],
                "colors": {"cat": "#111111", "dog": "#222222"},
            }
        }
        for is_dark in (False, True):
            dialog = self._dialog(groups, is_dark=is_dark, selected_name="animals")
            dialog.show()
            self.app.processEvents()
            pixmap = dialog.grab()
            self.assertFalse(pixmap.isNull())
            self.assertGreaterEqual(dialog.width(), 680)
            self.assertGreaterEqual(dialog.height(), 460)
            dialog.close()

    def test_new_group_dialog_supports_copy_and_blank_modes(self):
        dialog = NewClassGroupDialog(can_copy_project=True, is_dark=False)
        dialog.nameEdit.setText("new group")
        self.assertTrue(dialog.copy_project)
        dialog.blankRadio.setChecked(True)
        self.assertFalse(dialog.copy_project)
        self.assertEqual(dialog.group_name, "new group")
        dialog.show()
        self.app.processEvents()
        self.assertFalse(dialog.grab().isNull())
        dialog.close()


if __name__ == "__main__":
    unittest.main()
