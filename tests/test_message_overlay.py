import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QWidget

from utils.message import DialogOver


class MessageOverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        DialogOver._count[:] = [0] * len(DialogOver._count)
        while not DialogOver._instanceQueue.empty():
            DialogOver._instanceQueue.get_nowait()
        DialogOver._instances.clear()

    def test_long_notification_stays_inside_screen(self):
        parent = QWidget()
        screen_rect = self.app.primaryScreen().availableGeometry()
        parent.resize(720, 480)
        parent.move(screen_rect.right() - 400, screen_rect.top() + 20)
        parent.show()
        self.app.processEvents()

        dialog = DialogOver(
            parent,
            "SAM3 加载错误：" + "很长的诊断信息" * 100,
            "模型状态",
            "danger",
            _showTime=60_000,
        )
        self.app.processEvents()
        geometry = dialog.geometry()
        self.assertGreaterEqual(geometry.left(), screen_rect.left())
        self.assertLessEqual(geometry.right(), screen_rect.right())
        if sys.platform == "win32":
            self.assertIsNone(dialog.graphicsEffect())

        index = dialog._dialog_index
        dialog.closeDialog()
        parent.close()
        self.assertEqual(DialogOver._count[index], 0)


if __name__ == "__main__":
    unittest.main()
