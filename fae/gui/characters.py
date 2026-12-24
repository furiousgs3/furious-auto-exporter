"""Characters screen: operators and their skins (body, head, first-person arms), exported through Saluki."""
import json
from PySide6.QtCore import Qt, Signal, QSize, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QLinearGradient
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QScrollArea, QPushButton,
                               QButtonGroup, QSizePolicy, QPlainTextEdit, QCheckBox)
from . import theme
from .widgets import label, title, button, icon, FlowGrid
from ..names import _norm, DATA

OP_H = 150
SPECIAL = {"ctsfo": "CTSFO", "sas": "SAS", "uctf": "UCTF", "code": "Code", "infected": "Infected"}


def operators():
    """Operators with their skins: {"1_1": {"body": ..., "head": ..., "arms": ...}} (data "characters")."""
    data = json.loads(DATA.read_text(encoding="utf-8"))
    ops = []
    for code, info in data.get("characters", {}).items():
        ops.append({"codename": code, "name": SPECIAL.get(code, info.get("name") or code.title()),
                    "skins": info["skins"]})
    # story operators first, then Milsim, then the CDL team kits
    group = lambda o: 2 if o["codename"].startswith("cdl_") else 1 if o["codename"].startswith("milsim_") else 0
    return sorted(ops, key=lambda o: (group(o), o["name"].lower()))


def skin_label(s):
    """1_1 -> Skin 1, 3_2 -> Skin 3 · variant 2, male_home -> Male Home."""
    a, _, b = s.partition("_")
    if not a.isdigit():
        return s.replace("_", " ").title()
    return f"Skin {a}" + (f" · variant {b}" if b and b != "1" else "")


class OperatorCard(QPushButton):
    def __init__(self, op):
        super().__init__()
        self.op = op
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("kind", "card")
        self.setStyleSheet(f"min-height: {OP_H}px; max-height: {OP_H}px;")
        self.setFixedHeight(OP_H)
        self.setMinimumWidth(170)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setToolTip(op["codename"])
        self._hover = False

    def sizeHint(self):
        return QSize(180, OP_H)

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(theme.EMBER if on else "#3A3F48" if self._hover else "#262A31"), 1))
        p.setBrush(QColor(theme.PANEL if on else theme.CARD))
        p.drawRoundedRect(r, 12, 12)
        # monogram badge
        c = QRectF(16, 16, 56, 56)
        g = QLinearGradient(c.topLeft(), c.bottomRight())
        g.setColorAt(0, QColor("#FFA24D" if on else "#3A3F48"))
        g.setColorAt(1, QColor("#C92A06" if on else "#22252B"))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(c, 14, 14)
        p.setPen(QColor(theme.GROUND if on else theme.TEXT2))
        p.setFont(theme.title_font(24))
        p.drawText(c, Qt.AlignCenter, self.op["name"][:1].upper())
        p.setPen(QColor(theme.TEXT))
        p.setFont(theme.title_font(16))
        p.drawText(QRectF(16, OP_H - 66, r.width() - 32, 24), Qt.AlignLeft | Qt.AlignVCenter, self.op["name"])
        f = QFont("Inter")
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor(theme.MUTED))
        n = len(self.op["skins"])
        p.drawText(QRectF(16, OP_H - 40, r.width() - 32, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   f"{n} skin{'s' if n != 1 else ''}")
        f2 = QFont("Consolas")
        f2.setPixelSize(12)
        p.setFont(f2)
        p.drawText(QRectF(16, OP_H - 40, r.width() - 32, 20), Qt.AlignRight | Qt.AlignVCenter, self.op["codename"])


class CharactersPage(QWidget):
    export_clicked = Signal(dict, bool)    # operator, send to Blender

    def __init__(self):
        super().__init__()
        self.op = None
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        left = QWidget()
        lay = QVBoxLayout(left)
        lay.setContentsMargins(24, 24, 24, 0)
        lay.setSpacing(14)
        head = QHBoxLayout()
        head.addWidget(label("CHARACTERS", "lbl"))
        head.addStretch()
        lay.addLayout(head)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search operators (Price, Blackwell, Milsim...)")
        self.search.addAction(icon("search", theme.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh)
        lay.addWidget(self.search)
        self.grid = FlowGrid(min_w=180)
        self.cards = [OperatorCard(o) for o in operators()]
        self.group = QButtonGroup(self)
        for c in self.cards:
            self.group.addButton(c)
            c.clicked.connect(lambda _=False, c=c: self.select(c.op))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 4, 24)
        hl.addWidget(self.grid)
        hl.addStretch()
        scroll.setWidget(holder)
        lay.addWidget(scroll, 1)
        outer.addWidget(left, 1)

        side = QWidget()
        side.setObjectName("detail")
        side.setAttribute(Qt.WA_StyledBackground, True)
        side.setFixedWidth(400)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(24, 24, 24, 24)
        sl.setSpacing(12)
        self.name = title("Pick an operator", 26)
        self.sub = label("", "muted")
        sl.addWidget(self.name)
        sl.addWidget(self.sub)
        sl.addWidget(label("SKIN", "lbl"))
        self.skin_box = QWidget()
        self.skin_lay = QVBoxLayout(self.skin_box)
        self.skin_lay.setContentsMargins(0, 0, 0, 0)
        self.skin_lay.setSpacing(6)
        self.skin_group = QButtonGroup(self)
        sl.addWidget(self.skin_box)
        sl.addWidget(label("INCLUDE", "lbl"))
        self.with_head = QCheckBox("Head")
        self.with_head.setChecked(True)
        self.with_arms = QCheckBox("First-person arms (for FPP renders)")
        for c in (self.with_head, self.with_arms):
            sl.addWidget(c)
        self.models = label("", "muted", wrap=True)
        self.models.setStyleSheet("font-family: Consolas; font-size: 11px;")
        sl.addWidget(self.models)
        self.skin_group.buttonToggled.connect(lambda *_: self._show_models())
        self.with_head.toggled.connect(lambda *_: self._show_models())
        self.with_arms.toggled.connect(lambda *_: self._show_models())
        sl.addStretch()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(84)
        self.log.setPlaceholderText("Progress shows up here.")
        sl.addWidget(self.log)
        self.go = button("Export and send to Blender", "primary")
        self.only = button("Export only (.cast)")
        self.go.clicked.connect(lambda: self._export(True))
        self.only.clicked.connect(lambda: self._export(False))
        sl.addWidget(self.go)
        sl.addWidget(self.only)
        outer.addWidget(side)
        self.set_busy(False)
        self.refresh()

    def select(self, op):
        self.op = op
        self.name.setText(op["name"])
        self.sub.setText(f"Operator  ·  {op['codename']}")
        for b in self.skin_group.buttons():
            self.skin_group.removeButton(b)
            b.deleteLater()
        for i, sk in enumerate(op["skins"]):
            b = button(skin_label(sk), "chip", checkable=True)
            b.setProperty("skin", sk)
            b.setChecked(i == 0)
            self.skin_group.addButton(b)
            self.skin_lay.addWidget(b)
        self.set_busy(False)
        self._show_models()

    def picked(self):
        """Model names to export for the chosen skin and options."""
        b = self.skin_group.checkedButton()
        if not (self.op and b):
            return "", []
        sk = b.property("skin")
        m = self.op["skins"][sk]
        keys = ["body"] + (["head"] if self.with_head.isChecked() else []) + \
               (["arms"] if self.with_arms.isChecked() else [])
        return sk, [m[k] for k in keys if m.get(k)]

    def _show_models(self):
        _sk, models = self.picked()
        self.models.setText("\n".join(models))
        if self.op:
            self.with_arms.setEnabled(any(s.get("arms") for s in self.op["skins"].values()))

    def _export(self, send):
        if self.op:
            sk, models = self.picked()
            self.export_clicked.emit(dict(self.op, skin=sk, models=models), send)

    def set_busy(self, busy):
        ok = bool(self.op) and not busy
        self.go.setEnabled(ok)
        self.only.setEnabled(ok)

    def refresh(self):
        q = _norm(self.search.text().strip())
        self.grid.set_items([c for c in self.cards if not q or q in _norm(c.op["name"]) or q in c.op["codename"]])
