"""Exports screen: a library of every weapon and skin exported through the launcher."""
import time
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QSize, QRectF, QUrl
from PySide6.QtGui import QPainter, QPixmap, QColor, QPen, QFont, QDesktopServices
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QScrollArea, QPushButton,
                               QButtonGroup, QSizePolicy)
from . import theme
from .widgets import label, title, button, icon, FlowGrid, Animated, lerp_color, draw_picture, scaled, gun_outline
from .characters import silhouette
from .. import history
from ..names import _norm

CARD_H = 228


def ago(t):
    s = max(0, time.time() - (t or 0))
    for size, unit in ((86400 * 30, "month"), (86400 * 7, "week"), (86400, "day"), (3600, "hour"), (60, "minute")):
        if s >= size:
            n = int(s // size)
            return f"{n} {unit}{'s' if n > 1 else ''} ago"
    return "just now"


class ExportCard(Animated, QPushButton):
    def __init__(self, entry, picture):
        super().__init__()
        self.entry, self.picture = entry, picture or QPixmap()
        self.missing = not history.exists(entry)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("kind", "card")
        self.setMinimumWidth(200)
        self.setFixedHeight(CARD_H)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setStyleSheet(f"min-height: {CARD_H}px; max-height: {CARD_H}px;")
        self.setToolTip("\n".join(entry.get("files", [])))
        self._anim_init()

    def sizeHint(self):
        return QSize(220, CARD_H)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        grow = self._begin(p)
        hv, sel = self._hv, self._sel
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(lerp_color(lerp_color("#262A31", "#4A505A", hv), theme.EMBER, sel), 1 + 0.5 * sel))
        p.setBrush(lerp_color(lerp_color(theme.CARD, "#1C1F25", hv), theme.PANEL, sel))
        p.drawRoundedRect(r, 12, 12)
        area = QRectF(10, 10, r.width() - 20, CARD_H - 86)
        char = self.entry.get("kind") == "character"
        if not self.picture.isNull():
            p.save()
            if self.missing:
                p.setOpacity(p.opacity() * 0.35)
            draw_picture(p, self.picture, scaled(area.adjusted(4, 2, -4, -2), grow))
            p.restore()
        elif char:
            silhouette(p, area.adjusted(area.width() * 0.3, 6, -area.width() * 0.3, 0), "#3A3F48")
        else:
            gun_outline(p, area.adjusted(14, 16, -14, -16), "#5B6069")
        # kind badge
        f = QFont("Inter")
        f.setPixelSize(10)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        tag = "MISSING" if self.missing else ("SKIN" if char else "WEAPON")
        w = p.fontMetrics().horizontalAdvance(tag) + 16
        badge = QRectF(area.left() + 4, area.top() + 4, w, 18)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(14, 15, 18, 210))
        p.drawRoundedRect(badge, 9, 9)
        p.setPen(QColor(theme.BAD if self.missing else theme.EMBER_TEXT))
        p.drawText(badge, Qt.AlignCenter, tag)
        sw = r.width() - 28
        p.setPen(QColor(theme.TEXT))
        p.setFont(theme.title_font(15))
        p.drawText(QRectF(14, CARD_H - 72, sw, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(self.entry.get("name", ""), Qt.ElideRight, int(sw)))
        f2 = QFont("Inter")
        f2.setPixelSize(12)
        p.setFont(f2)
        p.setPen(QColor(theme.TEXT2))
        detail = self.entry.get("detail", "")
        if self.entry.get("camo_name"):
            detail = (detail + " · " if detail else "") + self.entry["camo_name"]
        p.drawText(QRectF(14, CARD_H - 50, sw, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(detail, Qt.ElideRight, int(sw)))
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(14, CARD_H - 30, sw, 18), Qt.AlignLeft | Qt.AlignVCenter, ago(self.entry.get("time")))


class ExportsPage(QWidget):
    reopen = Signal(dict)        # entry: import its files into Blender again
    view3d = Signal(dict)        # entry: show the weapon spinning

    def __init__(self, picture_fn):
        super().__init__()
        self.picture_fn, self.cards, self.export_dir = picture_fn, [], None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 0)
        lay.setSpacing(14)
        head = QHBoxLayout()
        head.addWidget(label("EXPORTS", "lbl"))
        head.addStretch()
        self.count = label("", "muted")
        head.addWidget(self.count)
        lay.addLayout(head)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search your exports")
        self.search.addAction(icon("search", theme.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh)
        lay.addWidget(self.search)
        chips = QHBoxLayout()
        chips.setSpacing(8)
        self.chips = QButtonGroup(self)
        for key, text in (("all", "All"), ("weapon", "Weapons"), ("character", "Skins")):
            b = button(text, "chip", checkable=True)
            b.setProperty("key", key)
            b.setChecked(key == "all")
            self.chips.addButton(b)
            chips.addWidget(b)
        chips.addStretch()
        self.chips.buttonClicked.connect(lambda _b: self.refresh())
        lay.addLayout(chips)

        self.grid = FlowGrid(min_w=210)
        self.group = QButtonGroup(self)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 4, 16)
        hl.addWidget(self.grid)
        hl.addStretch()
        self.scroll.setWidget(holder)
        lay.addWidget(self.scroll, 1)

        self.empty = QWidget()
        el = QVBoxLayout(self.empty)
        el.addStretch()
        el.addWidget(title("Nothing exported yet", 22), 0, Qt.AlignHCenter)
        hint = label("Weapons and skins you export show up here, ready to open in Blender again.", "muted", wrap=True)
        hint.setAlignment(Qt.AlignCenter)
        el.addWidget(hint)
        el.addStretch()
        lay.addWidget(self.empty, 1)

        bar = QWidget()
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(0, 12, 0, 20)
        bl.setSpacing(10)
        self.sel = label("Pick an export", "body")
        bl.addWidget(self.sel, 1)
        self.remove = button("Remove from library")
        self.remove.setToolTip("Only takes it off this list. The files stay on disk.")
        self.remove.clicked.connect(self.remove_current)
        bl.addWidget(self.remove)
        self.folder = button("Show in folder", icon_name="folder")
        self.folder.clicked.connect(self.show_folder)
        bl.addWidget(self.folder)
        self.v3d = button("3D view")
        self.v3d.setToolTip("See the weapon spinning, with its camo (rendered once, then instant)")
        self.v3d.clicked.connect(lambda: self.current() and self.view3d.emit(self.current().entry))
        bl.addWidget(self.v3d)
        self.open = button("Open in Blender", "primary")
        self.open.setFixedWidth(200)
        self.open.clicked.connect(lambda: self.current() and self.reopen.emit(self.current().entry))
        bl.addWidget(self.open)
        lay.addWidget(bar)
        self._enable(None)

    def current(self):
        return self.group.checkedButton()

    def _enable(self, card):
        self.remove.setEnabled(card is not None)
        self.folder.setEnabled(card is not None)
        self.v3d.setEnabled(card is not None and not card.missing and card.entry.get("kind") == "weapon")
        self.open.setEnabled(card is not None and not card.missing)

    def load(self):
        for c in self.cards:
            self.group.removeButton(c)
            c.deleteLater()
        self.cards = [ExportCard(e, self.picture_fn(e)) for e in history.load()]
        for c in self.cards:
            self.group.addButton(c)
            c.clicked.connect(lambda _=False, c=c: self.select(c))
        self.sel.setText("Pick an export")
        self._enable(None)
        self.refresh()

    def select(self, c):
        e = c.entry
        files = ", ".join(Path(f).name for f in e.get("files", []))
        state = f"<span style='color:{theme.BAD}'>files not found</span>" if c.missing else \
            f"<span style='color:{theme.MUTED}'>{files}</span>"
        self.sel.setText(f"<b>{e.get('name', '')}</b>&nbsp;&nbsp;{state}")
        self._enable(c)

    def show_folder(self):
        c = self.current()
        if not c or not c.entry.get("files"):
            return
        folder = Path(c.entry["files"][0]).parent
        while not folder.is_dir() and folder.parent != folder:
            folder = folder.parent
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def remove_current(self):
        c = self.current()
        if c:
            history.remove(c.entry["id"])
            self.load()

    def refresh(self):
        q = _norm(self.search.text().strip())
        key = self.chips.checkedButton().property("key") if self.chips.checkedButton() else "all"
        shown = [c for c in self.cards
                 if (key == "all" or c.entry.get("kind") == key)
                 and (not q or any(q in _norm(c.entry.get(k, "")) for k in ("name", "detail", "codename", "camo_name")))]
        self.grid.set_items(shown)
        self.count.setText(f"{len(shown)} of {len(self.cards)}" if self.cards else "")
        self.empty.setVisible(not self.cards)
        self.scroll.setVisible(bool(self.cards))
