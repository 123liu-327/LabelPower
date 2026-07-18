import os

from PySide6.QtCore import Qt, QRect, QSize
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QStyledItemDelegate, QStyle, QStyleOptionButton

from labelpaw.data.annotation_status import (
COMPLETED_STATUSES,
    STATUS_ANNOTATED,
    STATUS_CONFIRMED_EMPTY,
    STATUS_INVALID,
    STATUS_UNMARKED,
)


FILE_PATH_ROLE = Qt.UserRole + 101
STATUS_ROLE = Qt.UserRole + 102
ANNOTATION_COUNT_ROLE = Qt.UserRole + 103
STATUS_REASON_ROLE = Qt.UserRole + 104


def apply_file_status_filter(list_widget, filter_value):
    visible_items = []
    list_widget.blockSignals(True)
    try:
        for index in range(list_widget.count()):
            item = list_widget.item(index)
            status = item.data(STATUS_ROLE) or STATUS_UNMARKED
            if filter_value == "marked":
                visible = status in COMPLETED_STATUSES
            elif filter_value == "unmarked":
                visible = status not in COMPLETED_STATUSES
            else:
                visible = True
            item.setHidden(not visible)
            if visible:
                visible_items.append(item)
            else:
                item.setCheckState(Qt.Unchecked)
                item.setSelected(False)
    finally:
        list_widget.blockSignals(False)
    return visible_items

class FileStatusDelegate(QStyledItemDelegate):
    """Compact file row with a checkbox, filename and an accessible status chip."""

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), 38)

    def paint(self, painter, option, index):
        painter.save()
        rect = option.rect.adjusted(2, 1, -2, -1)
        status = index.data(STATUS_ROLE) or STATUS_UNMARKED
        path = index.data(FILE_PATH_ROLE) or index.data(Qt.DisplayRole) or ""
        count = int(index.data(ANNOTATION_COUNT_ROLE) or 0)

        is_dark = option.palette.window().color().lightness() < 128
        selected = bool(option.state & QStyle.State_Selected)
        if selected:
            bg = QColor("#DBEAFE" if not is_dark else "#1E3A5F")
        elif status in COMPLETED_STATUSES:
            bg = QColor(34, 197, 94, 24 if not is_dark else 32)
        else:
            bg = QColor(239, 68, 68, 20 if not is_dark else 28)
        painter.setPen(Qt.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, 7, 7)

        check_rect = QRect(rect.left() + 7, rect.center().y() - 8, 16, 16)
        check_opt = QStyleOptionButton()
        check_opt.rect = check_rect
        check_opt.state = QStyle.State_Enabled
        if index.data(Qt.CheckStateRole) == Qt.Checked:
            check_opt.state |= QStyle.State_On
        else:
            check_opt.state |= QStyle.State_Off
        style = option.widget.style() if option.widget else None
        if style:
            style.drawControl(QStyle.CE_CheckBox, check_opt, painter, option.widget)

        if status == STATUS_ANNOTATED:
            chip_text = f"已标记 {count}" if count else "已标记"
            status_color = QColor("#16A34A")
        elif status == STATUS_CONFIRMED_EMPTY:
            chip_text = "无目标"
            status_color = QColor("#16A34A")
        elif status == STATUS_INVALID:
            chip_text = "标注异常"
            status_color = QColor("#DC2626")
        else:
            chip_text = "未标记"
            status_color = QColor("#DC2626")

        chip_font = QFont(option.font)
        chip_font.setPointSize(max(8, chip_font.pointSize() - 1))
        chip_font.setBold(True)
        painter.setFont(chip_font)
        chip_width = painter.fontMetrics().horizontalAdvance(chip_text) + 16
        chip_rect = QRect(rect.right() - chip_width - 7, rect.center().y() - 11, chip_width, 22)
        chip_bg = QColor(status_color)
        chip_bg.setAlpha(30 if not is_dark else 50)
        painter.setBrush(chip_bg)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(chip_rect, 11, 11)
        painter.setPen(status_color)
        painter.drawText(chip_rect, Qt.AlignCenter, chip_text)

        dot_rect = QRect(check_rect.right() + 8, rect.center().y() - 4, 8, 8)
        painter.setPen(Qt.NoPen)
        painter.setBrush(status_color)
        painter.drawEllipse(dot_rect)

        filename = os.path.basename(str(path))
        text_rect = QRect(dot_rect.right() + 7, rect.top(), chip_rect.left() - dot_rect.right() - 12, rect.height())
        text_color = QColor("#0F172A" if not is_dark else "#E2E8F0")
        painter.setPen(QPen(text_color))
        text_font = QFont(option.font)
        text_font.setBold(selected)
        painter.setFont(text_font)
        elided = painter.fontMetrics().elidedText(filename, Qt.ElideMiddle, max(30, text_rect.width()))
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, elided)
        painter.restore()
