"""Camos screen: every camo you exported with Saluki, with previews, search and your own names."""
from PySide6.QtCore import Qt, Signal, QSize, QThread, QRectF
from PySide6.QtGui import QPainter, QPixmap, QColor, QPen, QFont, QPainterPath, QImage
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QScrollArea, QPushButton,
                               QButtonGroup, QSizePolicy)
from . import theme
from .widgets import label, title, button, icon, FlowGrid
from .. import camolib
from ..names import _norm

CAMO_H = 196


class PreviewThread(QThread):
    """Reads each camo's flags and preview off the UI thread (the camos folder can be slow)."""
    one = Signal(str, QImage, bool)

    def __init__(self, root, names, parent=None):
        super().__init__(parent)
        self.root, self.names = root, names

    def run(self):
        for name in self.names:
            if self.isInterruptionRequested():
                return
            special = camolib.is_special(self.root, name)
            path = camolib.preview(self.root, name)
            self.one.emit(name, QImage(path) if path else QImage(), special)


class CamoCard(QPushButton):
    def __init__(self, name, special):
        super().__init__()
        self.codename, self.special = name, special
        self.picture = QPixmap()
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("kind", "card")
        self.setFixedHeight(CAMO_H)
        self.setMinimumWidth(150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setStyleSheet(f"min-height: {CAMO_H}px; max-height: {CAMO_H}px;")
        self.refresh_name()
        self._hover = False

    def refresh_name(self):
        self.display = camolib.pretty(self.codename)
        self.weapon = camolib.info(self.codename).get("weapon", "")
        self.setToolTip(self.codename + (f"\nUnlocked with the {self.weapon}" if self.weapon else ""))
        self.update()

    def set_picture(self, img):
        self.picture = QPixmap.fromImage(img) if isinstance(img, QImage) else QPixmap(img)
        self.update()

    def sizeHint(self):
        return QSize(160, CAMO_H)

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        on = self.isChecked()
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.EMBER if on else "#3A3F48" if self._hover else "#262A31"), 1))
        p.setBrush(QColor(theme.PANEL if on else theme.CARD))
        p.drawRoundedRect(r, 12, 12)
        sw = r.width() - 16
        swatch = QRectF(8, 8, sw, CAMO_H - 64)
        clip = QPainterPath()
        clip.addRoundedRect(swatch, 8, 8)
        p.save()
        p.setClipPath(clip)
        if self.picture.isNull():
            p.fillRect(swatch, QColor("#1B1E24"))
        else:
            pm = self.picture
            s = max(swatch.width() / pm.width(), swatch.height() / pm.height())
            w, h = pm.width() * s, pm.height() * s
            p.drawPixmap(QRectF(swatch.center().x() - w / 2, swatch.center().y() - h / 2, w, h), pm,
                         QRectF(pm.rect()))
        p.restore()
        if self.special:
            badge = QRectF(swatch.right() - 74, swatch.top() + 6, 68, 18)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(14, 15, 18, 210))
            p.drawRoundedRect(badge, 9, 9)
            f = QFont("Inter")
            f.setPixelSize(10)
            f.setWeight(QFont.DemiBold)
            p.setFont(f)
            p.setPen(QColor(theme.EMBER_TEXT))
            p.drawText(badge, Qt.AlignCenter, "ANIMATED")
        p.setPen(QColor(theme.TEXT))
        p.setFont(theme.title_font(14))
        fm = p.fontMetrics()
        p.drawText(QRectF(12, CAMO_H - 50, sw - 4, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(self.display, Qt.ElideRight, int(sw - 4)))
        f2 = QFont("Consolas")
        f2.setPixelSize(11)
        p.setFont(f2)
        p.setPen(QColor(theme.MUTED))
        fm = p.fontMetrics()
        p.drawText(QRectF(12, CAMO_H - 28, sw - 4, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(self.weapon or self.codename, Qt.ElideMiddle, int(sw - 4)))


class CamosPage(QWidget):
    use_camo = Signal(str)          # codename: pick it for the next weapon export
    open_folder = Signal()

    def __init__(self):
        super().__init__()
        self.root, self.cards, self.thread = None, [], None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 0)
        lay.setSpacing(14)
        head = QHBoxLayout()
        head.addWidget(label("CAMOS", "lbl"))
        head.addStretch()
        self.count = label("", "muted")
        head.addWidget(self.count)
        lay.addLayout(head)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search camos by name, weapon or codename")
        self.search.addAction(icon("search", theme.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh)
        lay.addWidget(self.search)
        chips = QHBoxLayout()
        chips.setSpacing(8)
        self.chips = QButtonGroup(self)
        for key, text in (("all", "All"), ("special", "Animated"), ("named", "Named"), ("unnamed", "Unnamed")):
            b = button(text, "chip", checkable=True)
            b.setProperty("key", key)
            b.setChecked(key == "all")
            self.chips.addButton(b)
            chips.addWidget(b)
        chips.addStretch()
        self.chips.buttonClicked.connect(lambda _b: self.refresh())
        lay.addLayout(chips)

        self.grid = FlowGrid(min_w=160)
        self.group = QButtonGroup(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 4, 16)
        hl.addWidget(self.grid)
        hl.addStretch()
        scroll.setWidget(holder)
        lay.addWidget(scroll, 1)

        self.empty = QWidget()
        el = QVBoxLayout(self.empty)
        el.addStretch()
        el.addWidget(title("No camos yet", 22), 0, Qt.AlignHCenter)
        hint = label("In Saluki, search rex_camo_ and export the camos you want (Load camos must be on).\n"
                     "They show up here and in Blender's Apply Camo list.", "muted", wrap=True)
        hint.setAlignment(Qt.AlignCenter)
        el.addWidget(hint)
        ob = button("Open the camos folder", icon_name="folder")
        ob.clicked.connect(self.open_folder)
        el.addWidget(ob, 0, Qt.AlignHCenter)
        el.addStretch()
        lay.addWidget(self.empty, 1)

        # bottom bar: selected camo, rename, use
        bar = QWidget()
        bar.setObjectName("camobar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(0, 12, 0, 20)
        bl.setSpacing(10)
        self.sel = label("Pick a camo", "body")
        self.sel.setMinimumWidth(200)
        bl.addWidget(self.sel, 1)
        self.rename = QLineEdit()
        self.rename.setPlaceholderText("Give it its in-game name")
        self.rename.setFixedWidth(280)
        self.rename.returnPressed.connect(self.save_name)
        bl.addWidget(self.rename)
        self.save = button("Save name")
        self.save.clicked.connect(self.save_name)
        bl.addWidget(self.save)
        self.use = button("Use on weapon", "primary")
        self.use.setFixedWidth(200)
        self.use.clicked.connect(lambda: self.current() and self.use_camo.emit(self.current().codename))
        bl.addWidget(self.use)
        lay.addWidget(bar)
        self._enable(False)

    def _enable(self, on):
        for w in (self.rename, self.save, self.use):
            w.setEnabled(on)

    def current(self):
        return self.group.checkedButton()

    def load(self, root):
        """(Re)reads the camos folder and starts making previews."""
        self.root = str(root)
        if self.thread and self.thread.isRunning():
            self.thread.requestInterruption()
            self.thread.wait(3000)
        for c in self.cards:
            self.group.removeButton(c)
            c.deleteLater()
        names = camolib.list_camos(root)
        self.cards = [CamoCard(n, False) for n in names]
        by_name = {c.codename: c for c in self.cards}
        for c in self.cards:
            self.group.addButton(c)
            c.clicked.connect(lambda _=False, c=c: self.select(c))

        def got(n, img, special):
            c = by_name.get(n)
            if c:
                c.special = special
                if not img.isNull():
                    c.set_picture(img)
        self.thread = PreviewThread(root, names, self)
        self.thread.one.connect(got)
        self.thread.finished.connect(self.refresh)   # the Animated filter needs the flags
        self.thread.start()
        self.refresh()

    def select(self, c):
        self.sel.setText(f"<b>{c.display}</b>&nbsp;&nbsp;<span style='color:{theme.MUTED}'>{c.codename}</span>")
        self.rename.setText(camolib.names().get(c.codename, ""))
        self._enable(True)

    def save_name(self):
        c = self.current()
        if not c:
            return
        camolib.set_name(c.codename, self.rename.text())
        c.refresh_name()
        self.select(c)

    def refresh(self):
        q = _norm(self.search.text().strip())
        key = self.chips.checkedButton().property("key") if self.chips.checkedButton() else "all"
        known = camolib.names()
        shown = []
        for c in self.cards:
            if key == "special" and not c.special:
                continue
            if key == "named" and c.codename not in known:
                continue
            if key == "unnamed" and c.codename in known:
                continue
            if q and q not in _norm(c.codename) and q not in _norm(c.display) and q not in _norm(c.weapon):
                continue
            shown.append(c)
        self.grid.set_items(shown)
        self.count.setText(f"{len(shown)} of {len(self.cards)}" if self.cards else "")
        self.empty.setVisible(not self.cards)
        self.grid.parentWidget().parentWidget().parentWidget().setVisible(bool(self.cards))

    def stop(self):
        if self.thread and self.thread.isRunning():
            self.thread.requestInterruption()
            self.thread.wait(3000)
