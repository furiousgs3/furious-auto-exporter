"""Ctrl+K: one search box over weapons, operators, skins and camos."""
from PySide6.QtCore import Qt, Signal, QSize, QEvent, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QPainter, QColor, QIcon, QFont
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QGraphicsOpacityEffect
from . import theme
from .widgets import icon, label
from .. import favorites
from ..names import _norm

KIND_LABEL = {"weapon": "Weapon", "operator": "Operator", "skin": "Skin", "camo": "Camo"}
LIMIT = 40


class Entry:
    """One searchable thing: key ("weapon:ar_mike4"), title, subtitle, extra search words, picture fn."""
    __slots__ = ("key", "kind", "title", "sub", "words", "picture")

    def __init__(self, kind, ident, title, sub="", words="", picture=None):
        self.key, self.kind = f"{kind}:{ident}", kind
        self.title, self.sub, self.picture = title, sub, picture
        self.words = _norm(" ".join((title, sub, ident, words)))


class Palette(QWidget):
    """Dims the window and shows a search panel on top. Emits chosen(key)."""
    chosen = Signal(str)

    def __init__(self, parent, entries_fn):
        super().__init__(parent)
        self.entries_fn, self.entries = entries_fn, []
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("background: transparent;")
        self.panel = QWidget(self)
        self.panel.setObjectName("palette")
        self.panel.setAttribute(Qt.WA_StyledBackground, True)
        self.panel.setStyleSheet(
            f"#palette {{ background: {theme.PANEL}; border: 1px solid #343944; border-radius: 14px; }}"
            f"QListWidget {{ background: transparent; border: none; outline: none; }}"
            f"QListWidget::item {{ padding: 6px 8px; border-radius: 8px; color: {theme.TEXT}; }}"
            f"QListWidget::item:selected {{ background: #2A2018; color: {theme.TEXT}; }}")
        pl = QVBoxLayout(self.panel)
        pl.setContentsMargins(14, 14, 14, 10)
        pl.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search weapons, operators, skins and camos")
        self.search.addAction(icon("search", theme.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh)
        self.search.installEventFilter(self)
        pl.addWidget(self.search)
        self.list = QListWidget()
        self.list.setIconSize(QSize(56, 40))
        self.list.itemActivated.connect(self._activate)
        self.list.itemClicked.connect(self._activate)
        pl.addWidget(self.list, 1)
        self.foot = label("↑↓ to move · Enter to open · Ctrl+D to star · Esc to close", "muted")
        pl.addWidget(self.foot)
        self.hide()

    # -- show / hide ------------------------------------------------------------------
    def open(self):
        self.entries = self.entries_fn()
        self.setGeometry(self.parentWidget().rect())
        self._place()
        self.search.clear()
        self.refresh()
        self.show()
        self.raise_()
        eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(eff)
        self._fade = QPropertyAnimation(eff, b"opacity", self)
        self._fade.setDuration(140)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._fade.finished.connect(lambda: self.setGraphicsEffect(None))
        self._fade.start()
        self.search.setFocus()

    def close_palette(self):
        self.hide()

    def _place(self):
        w = min(680, self.width() - 80)
        self.panel.setGeometry((self.width() - w) // 2, 90, w, min(560, self.height() - 140))

    def resizeEvent(self, e):
        self._place()

    def paintEvent(self, e):
        QPainter(self).fillRect(self.rect(), QColor(6, 7, 9, 170))

    def mousePressEvent(self, e):
        if not self.panel.geometry().contains(e.position().toPoint()):
            self.close_palette()

    # -- results ----------------------------------------------------------------------
    def _item(self, entry):
        mark = "★ " if favorites.is_favorite(entry.key) else ""
        it = QListWidgetItem(f"{mark}{entry.title}\n{KIND_LABEL[entry.kind]}" + (f" · {entry.sub}" if entry.sub else ""))
        it.setData(Qt.UserRole, entry.key)
        it.setSizeHint(QSize(0, 52))
        pm = entry.picture() if entry.picture else None
        if pm and not pm.isNull():
            it.setIcon(QIcon(pm.scaled(112, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
        else:
            it.setIcon(icon({"weapon": "weapons", "operator": "characters", "skin": "characters",
                             "camo": "camos"}[entry.kind], theme.MUTED, 40))
        return it

    def _header(self, text):
        it = QListWidgetItem(text)
        it.setFlags(Qt.NoItemFlags)
        f = QFont("Inter")
        f.setPixelSize(11)
        f.setWeight(QFont.DemiBold)
        it.setFont(f)
        it.setForeground(QColor(theme.MUTED))
        return it

    def refresh(self):
        self.list.clear()
        q = _norm(self.search.text().strip())
        by_key = {e.key: e for e in self.entries}
        if not q:
            for head, keys in (("RECENT", favorites.recents()), ("FAVORITES", favorites.favorites())):
                found = [by_key[k] for k in keys if k in by_key]
                if found:
                    self.list.addItem(self._header(head))
                    for e in found:
                        self.list.addItem(self._item(e))
            if not self.list.count():
                self.list.addItem(self._header("Type to search everything. Star things with Ctrl+D."))
        else:
            words = q.split()
            hits = [e for e in self.entries if all(w in e.words for w in words)]
            # names that start with the search first, then favorites, then the rest
            hits.sort(key=lambda e: (not _norm(e.title).startswith(q), not favorites.is_favorite(e.key),
                                     list(KIND_LABEL).index(e.kind), e.title))
            for e in hits[:LIMIT]:
                self.list.addItem(self._item(e))
            if not hits:
                self.list.addItem(self._header("Nothing matches that."))
        self._select_first()

    def _select_first(self):
        for i in range(self.list.count()):
            if self.list.item(i).flags() & Qt.ItemIsEnabled:
                self.list.setCurrentRow(i)
                return

    def _move(self, step):
        i = self.list.currentRow()
        n = self.list.count()
        for _ in range(n):
            i = (i + step) % n
            if self.list.item(i).flags() & Qt.ItemIsEnabled:
                self.list.setCurrentRow(i)
                return

    def _activate(self, it):
        key = it.data(Qt.UserRole) if it else None
        if key:
            favorites.touch(key)
            self.close_palette()
            self.chosen.emit(key)

    def eventFilter(self, obj, e):
        if e.type() == QEvent.KeyPress:
            k = e.key()
            if k == Qt.Key_Escape:
                self.close_palette()
                return True
            if k in (Qt.Key_Down, Qt.Key_Up):
                self._move(1 if k == Qt.Key_Down else -1)
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter):
                self._activate(self.list.currentItem())
                return True
            if k == Qt.Key_D and e.modifiers() & Qt.ControlModifier:
                it = self.list.currentItem()
                if it and it.data(Qt.UserRole):
                    favorites.toggle(it.data(Qt.UserRole))
                    row = self.list.currentRow()
                    self.refresh()
                    self.list.setCurrentRow(min(row, self.list.count() - 1))
                return True
        return super().eventFilter(obj, e)
