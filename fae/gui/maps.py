"""Maps screen: whole multiplayer maps, exported once with GrayWolf and opened in Blender."""
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QSize, QRectF, QThread
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QPixmap, QPainterPath, QLinearGradient
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QScrollArea, QPushButton,
                               QButtonGroup, QSizePolicy, QComboBox)
from . import theme
from .widgets import label, title, button, icon, FlowGrid, Animated, lerp_color
from ..names import _norm

CARD_H = 120
TEXTURES = (("1k", "1K textures (light, fits any GPU)"), ("2k", "2K textures (sharper, needs 10 GB+ of GPU memory)"))


class ThumbThread(QThread):
    """Takes the missing card pictures of maps that were exported before cards had them, one at a time."""
    done = Signal(str)

    def __init__(self, exe, jobs, parent=None):
        super().__init__(parent)
        self.exe, self.jobs = exe, jobs           # [(code, blend, png)]

    def run(self):
        from .. import maps
        for code, blend, png in self.jobs:
            try:
                if maps.make_thumbnail(self.exe, blend, png):
                    self.done.emit(code)
            except Exception:
                pass


class MapCard(Animated, QPushButton):
    def __init__(self, m, ready, thumb=None):
        super().__init__()
        self.m, self.ready = m, ready
        self.pm = QPixmap()
        self.set_thumb(thumb)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("kind", "card")
        self.setMinimumWidth(200)
        self.setFixedHeight(CARD_H)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setStyleSheet(f"min-height: {CARD_H}px; max-height: {CARD_H}px;")
        self.setToolTip(m["code"])
        self._anim_init()

    def sizeHint(self):
        return QSize(220, CARD_H)

    def set_thumb(self, path):
        self.pm = QPixmap(str(path)) if path and Path(path).is_file() else QPixmap()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self._begin(p)
        hv, sel = self._hv, self._sel
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(lerp_color(lerp_color("#262A31", "#4A505A", hv), theme.EMBER, sel), 1 + 0.5 * sel))
        p.setBrush(lerp_color(lerp_color(theme.CARD, "#1C1F25", hv), theme.PANEL, sel))
        p.drawRoundedRect(r, 12, 12)
        if not self.pm.isNull():                 # the map's own picture, darker at the bottom for the name
            clip = QPainterPath()
            clip.addRoundedRect(r.adjusted(1, 1, -1, -1), 11, 11)
            p.save()
            p.setClipPath(clip)
            pm = self.pm.scaled(int(r.width()), int(r.height()), Qt.KeepAspectRatioByExpanding,
                                Qt.SmoothTransformation)
            p.setOpacity(0.55 + 0.35 * max(hv, sel))
            p.drawPixmap(int((r.width() - pm.width()) / 2), int((r.height() - pm.height()) / 2), pm)
            p.setOpacity(1.0)
            g = QLinearGradient(0, r.height() * 0.3, 0, r.height())
            g.setColorAt(0, QColor(14, 15, 18, 0))
            g.setColorAt(1, QColor(14, 15, 18, 235))
            p.fillRect(r, g)
            p.restore()
            p.setPen(QPen(lerp_color("#262A31", theme.EMBER, sel), 1 + 0.5 * sel))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, 12, 12)
        else:
            icon("maps", theme.EMBER if sel > 0.5 else "#5B6069", 28).paint(p, 16, 16, 34, 34)
        if self.ready:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.OK))
            p.drawEllipse(QRectF(r.width() - 24, 18, 9, 9))
        p.setPen(QColor(theme.TEXT))
        p.setFont(theme.title_font(17))
        p.drawText(QRectF(16, 58, r.width() - 32, 26), Qt.AlignLeft | Qt.AlignVCenter, self.m["name"])
        f = QFont("Consolas")
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(16, 86, r.width() - 32, 20), Qt.AlignLeft | Qt.AlignVCenter, self.m["code"])
        if self.m.get("big"):
            p.drawText(QRectF(16, 86, r.width() - 32, 20), Qt.AlignRight | Qt.AlignVCenter, "Warzone / DMZ")


class MapsPage(QWidget):
    build_clicked = Signal(dict, str)      # map, texture size
    open_clicked = Signal(dict, str)
    folder_clicked = Signal(dict, str)

    def __init__(self):
        super().__init__()
        self.m, self.cards, self.is_ready = None, [], (lambda m, size: False)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        left = QWidget()
        lay = QVBoxLayout(left)
        lay.setContentsMargins(24, 24, 24, 0)
        lay.setSpacing(14)
        head = QHBoxLayout()
        head.addWidget(label("MAPS", "lbl"))
        head.addStretch()
        self.count = label("", "muted")
        head.addWidget(self.count)
        lay.addLayout(head)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search maps (Shipment, Shoothouse...)")
        self.search.addAction(icon("search", theme.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh)
        lay.addWidget(self.search)
        self.grid = FlowGrid(min_w=200)
        self.group = QButtonGroup(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 4, 24)
        hl.addWidget(self.grid)
        hl.addStretch()
        scroll.setWidget(holder)
        lay.addWidget(scroll, 1)
        self.empty = label("No maps found. Check the game folder in Settings.", "muted")
        self.empty.hide()
        lay.addWidget(self.empty)
        outer.addWidget(left, 1)

        side = QWidget()
        side.setObjectName("detail")
        side.setAttribute(Qt.WA_StyledBackground, True)
        side.setFixedWidth(400)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(24, 24, 24, 24)
        sl.setSpacing(12)
        self.name = title("Pick a map", 26)
        self.sub = label("", "muted")
        sl.addWidget(self.name)
        sl.addWidget(self.sub)
        sl.addWidget(label("TEXTURES", "lbl"))
        self.size = QComboBox()
        for key, text in TEXTURES:
            self.size.addItem(text, key)
        self.size.currentIndexChanged.connect(lambda _i: self._update())
        sl.addWidget(self.size)
        self.info = label("The first export reads the game files (a few minutes). After that a map "
                          "takes about a minute and opens in Blender ready to render: the map's own sky "
                          "and sun, in metres, so weapons sent at 0.011 fit. Needs Blender 5.", "muted", wrap=True)
        sl.addWidget(self.info)
        self.state = label("", "muted", wrap=True)
        sl.addWidget(self.state)
        sl.addStretch()
        self.go = button("Export and open in Blender", "primary")
        self.go.clicked.connect(lambda: self.m and self.build_clicked.emit(self.m, self.size.currentData()))
        sl.addWidget(self.go)
        row = QHBoxLayout()
        self.open_btn = button("Open in Blender")
        self.open_btn.clicked.connect(lambda: self.m and self.open_clicked.emit(self.m, self.size.currentData()))
        self.folder_btn = button("Open folder", None, "folder")
        self.folder_btn.clicked.connect(lambda: self.m and self.folder_clicked.emit(self.m, self.size.currentData()))
        row.addWidget(self.open_btn)
        row.addWidget(self.folder_btn)
        sl.addLayout(row)
        outer.addWidget(side)
        self._update()

    def set_maps(self, maps, is_ready, thumb=lambda m: None):
        """maps = [{code, name, big, size_mb}], is_ready(map, size) -> bool (a .blend exists),
        thumb(map) -> the card picture's path or None."""
        self.thumb = thumb
        self.is_ready = is_ready
        for c in self.cards:
            self.group.removeButton(c)
            c.deleteLater()
        self.cards = [MapCard(m, any(is_ready(m, k) for k, _t in TEXTURES), thumb(m)) for m in maps]
        for c in self.cards:
            self.group.addButton(c)
            c.clicked.connect(lambda _=False, c=c: self.select(c.m))
        self.refresh()
        if self.cards and not self.m:
            self.cards[0].setChecked(True)
            self.select(self.cards[0].m)

    def refresh(self):
        q = _norm(self.search.text().strip())
        shown = [c for c in self.cards if not q or q in _norm(c.m["name"]) or q in _norm(c.m["code"])]
        self.grid.set_items(shown)
        self.empty.setVisible(not self.cards)
        self.count.setText(f"{len(shown)} of {len(self.cards)} maps")

    def thumb_ready(self, code):
        for c in self.cards:
            if c.m["code"] == code:
                c.set_thumb(self.thumb(c.m))

    def select(self, m):
        self.m = m
        self._update()

    def mark_ready(self, m):
        for c in self.cards:
            if c.m["code"] == m["code"]:
                c.ready = True
                c.set_thumb(self.thumb(c.m))
        self._update()

    def _update(self):
        m = self.m
        self.go.setEnabled(bool(m))
        if not m:
            self.open_btn.setEnabled(False)
            self.folder_btn.setEnabled(False)
            return
        self.name.setText(m["name"])
        size_mb = m.get("size_mb")
        size = (f"{size_mb / 1024:.1f} GB" if size_mb >= 1024 else f"{size_mb:.0f} MB") if size_mb else ""
        self.sub.setText(m["code"] + (f"  ·  {size} of game files" if size else ""))
        ready = self.is_ready(m, self.size.currentData())
        self.open_btn.setEnabled(ready)
        self.folder_btn.setEnabled(ready)
        self.go.setText("Export again" if ready else "Export and open in Blender")
        self.state.setText("Already exported: open it in Blender." if ready else "Not exported yet.")
        if m.get("big"):
            self.state.setText(self.state.text() + " Warzone and DMZ maps are huge: use 1K textures.")
