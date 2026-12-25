"""3D view: a weapon spinning, made of pictures rendered once by Blender. Drag to turn it,
it spins by itself when left alone."""
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QSizePolicy
from . import theme
from .widgets import label


class Turntable(QLabel):
    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(480, 270)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setStyleSheet(f"background: {theme.CARD}; border-radius: 12px; color: {theme.MUTED};")
        self.setCursor(Qt.OpenHandCursor)
        self.frames, self.i, self._drag = [], 0, None
        self.timer = QTimer(self)
        self.timer.timeout.connect(lambda: self.show_frame(self.i + 1))
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.timeout.connect(lambda: self.timer.start(70))

    def load(self, folder):
        self.frames = [QPixmap(str(p)) for p in sorted(Path(folder).glob("*.png"))]
        self.show_frame(0)
        self.timer.start(70)

    def show_frame(self, i):
        if not self.frames:
            return
        self.i = i % len(self.frames)
        pm = self.frames[self.i]
        self.setPixmap(pm.scaled(self.size() - QSize(16, 16), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.show_frame(self.i)

    def mousePressEvent(self, e):
        self._drag = (e.position().x(), self.i)
        self.timer.stop()
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._drag and self.frames:
            x0, i0 = self._drag
            step = max(4.0, self.width() / len(self.frames) / 1.5)
            self.show_frame(i0 - int((e.position().x() - x0) / step))

    def mouseReleaseEvent(self, e):
        self._drag = None
        self.setCursor(Qt.OpenHandCursor)
        self.idle.start(2500)


class View3D(QDialog):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(1000, 640)
        lay = QVBoxLayout(self)
        self.view = Turntable()
        self.view.setText("Rendering the 3D view...")
        lay.addWidget(self.view, 1)
        self.status = label("Drag to turn it. It spins by itself when you let go.", "muted")
        lay.addWidget(self.status)

    def progress(self, done, total):
        self.view.setText(f"Rendering the 3D view... {done}/{total}")

    def ready(self, folder):
        self.view.load(folder)

    def failed(self, msg):
        self.view.setText("Could not render the 3D view")
        self.status.setText(msg[-300:])
