# -*- coding: utf-8 -*-
"""
@Auth ： 落花不写码
@File ：message.py
@IDE ：PyCharm
@Motto:学习新思想，争做新青年
@Email ：179958974@qq.com
@qq ：179958974
"""
import sys
import queue
# from PyQt5.QtWidgets import (
#     QApplication,
#     QWidget,
#     QPushButton, QHBoxLayout, QVBoxLayout,
# )
# from PyQt5.QtCore import (
#     QPoint,
#     Qt,
#     QTimer,
#     QPropertyAnimation,
#     QEasingCurve,
# )
# from PyQt5.QtGui import (
#     QPixmap,
#     QFont,
#     QPainter,
#     QPaintEvent,
#     QColor,
#     QFontMetrics, )

import queue
from PySide6.QtWidgets import QWidget, QGraphicsDropShadowEffect, QApplication, QPushButton, QHBoxLayout, QVBoxLayout
from PySide6.QtCore import QPoint, Qt, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont, QPainter, QPaintEvent, QColor, QFontMetrics


class DialogOver(QWidget):
    _instanceWidget: queue.Queue = queue.Queue(7)
    _instanceDel: queue.Queue = queue.Queue(7)
    _instanceQueue: queue.Queue = queue.Queue(7)
    _instances: list = []
    _count: list = [0, 0, 0, 0, 0, 0, 0]

    def __new__(cls, *args, **kwargs) -> None:
        try:
            _index = cls._count.index(0)
        except ValueError:
            return
        cls._count[_index] = 1
        instance = super(DialogOver, cls).__new__(cls)
        instance._dialog_index = _index
        instance._slot_released = False
        cls._instances.append(instance)
        return instance

    def __del__(self) -> None:
        self._release_slot()

    def _release_slot(self) -> None:
        if getattr(self, "_slot_released", True):
            return
        index = getattr(self, "_dialog_index", None)
        if isinstance(index, int) and 0 <= index < len(DialogOver._count):
            DialogOver._count[index] = 0
        self._slot_released = True

    def __init__(self,
                 parent: QWidget,
                 text: str,
                 title: str = "",
                 flags: str = "info",
                 _showTime: int = 3000,
                 _dieTime: int = 500,
                 ):
        super().__init__()

        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.title = title
        self.text = text
        self.flags = flags
        self.parent_widget = parent

        # 优化 1：配色体系（类似 Element UI）
        self.QBackgroundColor = QColor(240, 249, 235)
        self.QBorder = QColor(227, 249, 214)
        self.QTextColor = QColor(103, 194, 58)
        self.icon_text = "✅"

        self.w = 300
        self.h = 60

        # 先计算实际文本宽度，确定窗口真实大小
        titleFont = QFont('Microsoft YaHei', 10, QFont.Bold)
        textFont = QFont('Microsoft YaHei', 9)
        titleWidth = QFontMetrics(titleFont).horizontalAdvance(self.title)
        textWidth = QFontMetrics(textFont).horizontalAdvance(self.text)
        self.w = max(250, 60 + max(titleWidth, textWidth) + 30)

        screen = parent.screen() if parent is not None else QApplication.primaryScreen()
        if screen is not None:
            self.w = min(self.w, max(250, screen.availableGeometry().width() - 60))

        # 窗口大小匹配内容 + 阴影边距，避免 UpdateLayeredWindowIndirect 警告
        self.resize(self.w + 20, self.h + 20)
        self._dieTime = _dieTime

        # 添加前端级别的高级阴影效果
        # Qt 6.4 on Windows can pass a negative dirty rectangle to
        # UpdateLayeredWindowIndirect when a shadow extends beyond a
        # translucent top-level window.
        if sys.platform != "win32":
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setOffset(0, 4)
            shadow.setBlurRadius(15)
            shadow.setColor(QColor(0, 0, 0, 40))
            self.setGraphicsEffect(shadow)

        self.moveDialog()

        self.showTime = QTimer(self)
        self.showTime.setSingleShot(True)
        self.showTime.start(_showTime)
        self.showTime.timeout.connect(self.disDialog)

        self.dieTime = QTimer(self)
        self.dieTime.setSingleShot(True)
        self.dieTime.start(_showTime + _dieTime + 50)
        self.dieTime.timeout.connect(self.closeDialog)
        self.show()

    def paintStatus(self, flags):
        if flags == "success":
            self.QBackgroundColor = QColor(240, 249, 235)
            self.QBorder = QColor(227, 249, 214)
            self.QTextColor = QColor(103, 194, 58)
            self.icon_text = "✅"
        elif flags == "warning":
            self.QBackgroundColor = QColor(253, 246, 236)
            self.QBorder = QColor(250, 236, 216)
            self.QTextColor = QColor(230, 162, 60)
            self.icon_text = "⚠️"
        elif flags == "danger":
            self.QBackgroundColor = QColor(254, 240, 240)
            self.QBorder = QColor(253, 226, 226)
            self.QTextColor = QColor(245, 108, 108)
            self.icon_text = "❌"
        elif flags == "info":
            self.QBackgroundColor = QColor(237, 242, 252)
            self.QBorder = QColor(217, 236, 255)
            self.QTextColor = QColor(64, 158, 255)
            self.icon_text = "ℹ️"

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.paintStatus(self.flags)
        self.drawDialog(event, painter)

    def drawDialog(self, event: QPaintEvent, painter: QPainter) -> None:
        # 设置字体
        titleFont = QFont('Microsoft YaHei', 10, QFont.Bold)
        textFont = QFont('Microsoft YaHei', 9)
        iconFont = QFont('Segoe UI Emoji', 14)

        availableTextWidth = max(40, self.w - 75)
        titleText = QFontMetrics(titleFont).elidedText(self.title, Qt.ElideRight, availableTextWidth)
        bodyText = QFontMetrics(textFont).elidedText(self.text, Qt.ElideRight, availableTextWidth)

        # 绘制背景矩形 (预留阴影边距)
        rect = event.rect()
        rect.setWidth(self.w)
        rect.setHeight(self.h)
        rect.translate(10, 10)  # 偏移以留出左侧和顶部的阴影

        painter.setPen(self.QBorder)
        painter.setBrush(self.QBackgroundColor)
        painter.drawRoundedRect(rect, 6.0, 6.0)

        # 画图标 (使用系统 Emoji)
        painter.setFont(iconFont)
        painter.setPen(self.QTextColor)
        painter.drawText(25, 10, 30, self.h, Qt.AlignVCenter | Qt.AlignLeft, self.icon_text)

        # 画标题
        painter.setFont(titleFont)
        painter.drawText(60, 18, availableTextWidth, QFontMetrics(titleFont).height(), Qt.AlignLeft, titleText)

        # 画内容
        painter.setFont(textFont)
        painter.setPen(QColor(96, 98, 102))  # 文本颜色用深灰色
        painter.drawText(60, 38, availableTextWidth, QFontMetrics(textFont).height(), Qt.AlignLeft, bodyText)

    def moveDialog(self) -> None:
        # 优化 3：定位在主窗口的右上方，并带有顺滑的从右侧滑入动画
        if self.parent_widget:
            # 获取主窗口在屏幕上的绝对坐标
            parent_pos = self.parent_widget.mapToGlobal(QPoint(0, 0))
            # X 坐标 = 主窗口右侧边缘 - 提示框宽度 - 边距
            x = parent_pos.x() + self.parent_widget.width() - self.w - 30
            # Y 坐标 = 主窗口顶部向下偏移 + 堆叠计算
            y = parent_pos.y() + 60 + (self._dialog_index * (self.h + 15))
        else:
            x, y = 100, 100

        screen = self.parent_widget.screen() if self.parent_widget else QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            x = min(max(x, available.left() + 8), available.right() - self.width() - 8)
            y = min(max(y, available.top() + 8), available.bottom() - self.height() - 8)

        start_x = x + 40
        if screen is not None:
            start_x = min(start_x, screen.availableGeometry().right() - self.width() - 8)
        self._move_animation = QPropertyAnimation(self, b"pos", self)
        # 从右侧 100 像素外滑入
        self._move_animation.setStartValue(QPoint(start_x, y))
        self._move_animation.setEndValue(QPoint(x, y))
        self._move_animation.setDuration(450)
        self._move_animation.setEasingCurve(QEasingCurve.OutCubic)
        self._move_animation.start()

    def disDialog(self) -> None:
        self._fade_animation = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_animation.setStartValue(1)
        self._fade_animation.setEndValue(0)
        self._fade_animation.setDuration(self._dieTime)
        self._fade_animation.start()

    def closeDialog(self) -> None:
        if self in DialogOver._instances:
            DialogOver._instances.remove(self)
        self._release_slot()
        self.close()


class Window(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Window")
        self.resize(450, 650)

        layout = QVBoxLayout(self)
        buttonLayout = QHBoxLayout()

        button1 = QPushButton("success", self)
        button2 = QPushButton("warning", self)
        button3 = QPushButton("danger", self)
        button4 = QPushButton("info", self)

        buttonLayout.addWidget(button1)
        buttonLayout.addWidget(button2)
        buttonLayout.addWidget(button3)
        buttonLayout.addWidget(button4)

        layout.addStretch(1)
        layout.addLayout(buttonLayout)

        button1.clicked.connect(lambda x: self.dialog(title="success标题", text="success的内容", flags="success"))
        button2.clicked.connect(lambda x: self.dialog(title="warning标题", text="warning内容", flags="warning"))
        button3.clicked.connect(lambda x: self.dialog(title="danger标题", text="danger内容", flags="danger"))
        button4.clicked.connect(lambda x: self.dialog(title="info标题", text="info内容", flags="info"))

    def dialog(self, title, text, flags) -> None:
        DialogOver(parent=self, title=title, text=text, flags=flags)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    demo = Window()
    demo.show()
    sys.exit(app.exec())
