"""Full-window "working" overlay: blocks clicks while a long task runs."""
from PySide6.QtCore import Qt, QTimer, QRectF, QEvent, Signal
from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QFrame, QPushButton

from . import theme


class Spinner(QWidget):
    def __init__(self, size=44, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.angle = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

    def _tick(self):
        self.angle = (self.angle + 8) % 360
        self.update()

    def start(self):
        self.timer.start(16)

    def stop(self):
        self.timer.stop()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(4, 4, self.width() - 8, self.height() - 8)
        p.setPen(QPen(QColor(theme.LINE2), 4))
        p.drawEllipse(r)
        pen = QPen(QColor(theme.EMBER), 4)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(r, int(-self.angle * 16), 100 * 16)


class BusyOverlay(QWidget):
    """Covers its parent, eats every click and shows a centered card with a spinner."""
    cancel_clicked = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("BusyOverlay { background: rgba(8, 9, 11, 185); }")
        self.card = QFrame(self)
        self.card.setObjectName("busycard")
        self.card.setStyleSheet(f"#busycard {{ background: {theme.PANEL}; border: 1px solid {theme.LINE2};"
                                f" border-radius: 16px; }}")
        self.card.setFixedWidth(440)
        l = QVBoxLayout(self.card)
        l.setContentsMargins(32, 30, 32, 26)
        l.setSpacing(12)
        self.spin = Spinner()
        l.addWidget(self.spin, 0, Qt.AlignHCenter)
        self.title = QLabel()
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setWordWrap(True)
        self.title.setStyleSheet("font-family: 'Space Grotesk'; font-size: 18px; font-weight: 700;")
        l.addWidget(self.title)
        self.detail = QLabel()
        self.detail.setAlignment(Qt.AlignCenter)
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.detail.setStyleSheet(f"color: {theme.TEXT2}; font-size: 13px;")
        l.addWidget(self.detail)
        self.status = QLabel()
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setWordWrap(True)
        self.status.setStyleSheet(f"color: {theme.MUTED}; font-family: Consolas, monospace; font-size: 11px;")
        l.addWidget(self.status)
        self.cancel = QPushButton("Cancel")
        self.cancel.setCursor(Qt.PointingHandCursor)
        self.cancel.clicked.connect(self.cancel_clicked)
        l.addWidget(self.cancel, 0, Qt.AlignHCenter)
        self.setFocusPolicy(Qt.StrongFocus)
        parent.installEventFilter(self)
        self.hide()

    def eventFilter(self, obj, e):
        if obj is self.parent() and e.type() == QEvent.Resize:
            self._fit()
        return False

    def _fit(self):
        self.setGeometry(self.parent().rect())
        self.card.adjustSize()
        self.card.move((self.width() - self.card.width()) // 2, (self.height() - self.card.height()) // 2)

    def start(self, title, detail="", cancellable=False):
        self.title.setText(title)
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))
        self.status.setText("")
        self.status.hide()
        self.cancel.setVisible(cancellable)
        self.cancel.setEnabled(True)
        self._fit()
        self.show()
        self.raise_()
        self.spin.start()
        self.setFocus()

    def set_title(self, title):
        self.title.setText(title)
        self._fit()

    def set_detail(self, text):
        # Lines starting with "✓ " (parts already exported) are shown in green
        if "\n✓ " in "\n" + (text or ""):
            from html import escape
            from .. import i18n
            rows = []
            for line in text.split("\n"):
                if line.startswith("✓ "):
                    rows.append(f'<span style="color:{theme.OK}">✓ {escape(line[2:])}</span>')
                else:
                    rows.append(escape(i18n.t(line)))
            text = "<br>".join(rows)
        self.detail.setText(text)
        self.detail.setVisible(bool(text))
        self._fit()

    def set_status(self, text):
        text = text.strip()
        if not text:
            return
        self.status.setText(text if len(text) < 140 else text[:137] + "...")
        self.status.show()
        self._fit()

    def stop(self):
        self.spin.stop()
        self.hide()

    # swallow input so nothing underneath reacts
    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        e.accept()

    def wheelEvent(self, e):
        e.accept()

    def keyPressEvent(self, e):
        e.accept()
