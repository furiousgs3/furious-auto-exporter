"""Characters screen: operators and their skins (body, head, first-person arms), exported through Saluki."""
import json
from PySide6.QtCore import Qt, Signal, QSize, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QLinearGradient
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QScrollArea, QPushButton,
                               QButtonGroup, QSizePolicy, QPlainTextEdit, QCheckBox, QGridLayout)
from . import theme
from .widgets import label, title, button, icon, FlowGrid, draw_picture, Animated, lerp_color, scaled, draw_star
from PySide6.QtGui import QPixmap, QPainterPath
from .. import thumbs, favorites
from ..names import _norm, DATA

OP_H = 190
SKIN_W, SKIN_H = 104, 150


RARITY = {"Base": "#8A9099", "Rare": "#4C8DFF", "Epic": "#A55CFF", "Legendary": "#FFB02E",
          "Ultra": "#FF5A1F", "BlackCell": "#E8E8E8"}


def skin_picture(key, small=False):
    """Game icon of the skin, else a render made after you exported it, else None."""
    own = thumbs.char_thumb(key)
    return thumbs.skin_icon(key, small) or (str(own) if own.is_file() else None)


def silhouette(p, r, color):
    """Simple bust drawing for skins without a picture."""
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    cx, top, w, h = r.center().x(), r.top(), r.width(), r.height()
    head = min(w, h) * 0.30
    p.drawEllipse(QRectF(cx - head / 2, top + h * 0.18, head, head * 1.15))
    body = QPainterPath()
    bt = top + h * 0.18 + head * 1.25
    body.moveTo(cx - w * 0.36, r.bottom())
    body.cubicTo(cx - w * 0.36, bt, cx - w * 0.2, bt, cx, bt)
    body.cubicTo(cx + w * 0.2, bt, cx + w * 0.36, bt, cx + w * 0.36, r.bottom())
    body.closeSubpath()
    p.drawPath(body)
SPECIAL = {"ctsfo": "CTSFO", "sas": "SAS", "uctf": "UCTF", "code": "Code", "infected": "Infected"}


def operators():
    """Operators with their skins: {"1_1": {"body": ..., "head": ..., "arms": ...}} (data "characters")."""
    data = json.loads(DATA.read_text(encoding="utf-8"))
    ops = []
    for code, info in data.get("characters", {}).items():
        ops.append({"codename": code, "name": SPECIAL.get(code, info.get("name") or code.title()),
                    "skins": info["skins"], "named": "wiki" in info})
    # story operators first, then Milsim, then the CDL team kits
    group = lambda o: 2 if o["codename"].startswith("cdl_") else 0 if o["named"] else 1
    return sorted(ops, key=lambda o: (group(o), o["name"].lower()))


def skin_label(key, info=None):
    """The skin's real name, else 1_1 -> Skin 1, 3_2 -> Skin 3 · variant 2, male_home -> Male Home."""
    info = info or {}
    if info.get("name"):
        return info["name"]
    op = info.get("model_op")
    s = key[len(op) + 1:] if op and key.startswith(op + "_") else key
    a, _, b = s.partition("_")
    if not a.isdigit():
        return s.replace("_", " ").title()
    return f"Skin {a}" + (f" · variant {b}" if b and b != "1" else "")


class OperatorCard(Animated, QPushButton):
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
        self._anim_init()
        self.picture = QPixmap()
        self._path = None
        self.load_picture()

    def load_picture(self):
        path = next((pth for sk in self.op["skins"] if (pth := skin_picture(sk, small=True))), None)
        if path != self._path:
            self._path = path
            self.picture = QPixmap(path) if path else QPixmap()
            if path:
                self.picture_in()
        self.update()

    def sizeHint(self):
        return QSize(180, OP_H)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        grow = self._begin(p)
        on, hv, sel = self.isChecked(), self._hv, self._sel
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(lerp_color(lerp_color("#262A31", "#4A505A", hv), theme.EMBER, sel), 1 + 0.5 * sel))
        p.setBrush(lerp_color(lerp_color(theme.CARD, "#1C1F25", hv), theme.PANEL, sel))
        p.drawRoundedRect(r, 12, 12)
        art = QRectF(8, 8, r.width() - 16, OP_H - 82)
        if not self.picture.isNull():
            p.save()
            p.setOpacity(p.opacity() * self._pic)
            p.setClipRect(art.adjusted(-6, -6, 6, 0))
            draw_picture(p, self.picture, scaled(art, grow))
            p.restore()
        else:
            silhouette(p, art.adjusted(art.width() * 0.3, 6, -art.width() * 0.3, 0),
                       "#5A3424" if on else "#2E323A")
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
        if favorites.is_favorite("operator:" + self.op["codename"]):
            draw_star(p, QPointF(r.width() - 20, 22), 8, theme.EMBER)


class SkinTile(Animated, QPushButton):
    """A skin: its picture (or a bust drawing) and its name."""
    def __init__(self, skin, info):
        super().__init__()
        self.skin, self.info, self.text = skin, info, skin_label(skin, info)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("kind", "card")
        self.setStyleSheet(f"min-height: {SKIN_H}px; max-height: {SKIN_H}px; min-width: {SKIN_W}px; max-width: {SKIN_W}px;")
        self.setFixedSize(SKIN_W, SKIN_H)
        self.setProperty("skin", skin)
        self.setToolTip(" · ".join(x for x in (self.text, info.get("rarity")) if x) + f"\n{skin}")
        self._anim_init()
        self._path = None
        self.picture = QPixmap()
        self.load_picture()

    def load_picture(self):
        path = skin_picture(self.skin)
        if path != self._path:
            self._path = path
            self.picture = QPixmap(path) if path else QPixmap()
            if path:
                self.picture_in()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        grow = self._begin(p)
        on, hv, sel = self.isChecked(), self._hv, self._sel
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        rc = QColor(RARITY.get(self.info.get("rarity"), "#3A3F48"))
        base = lerp_color(theme.CARD, theme.PANEL, sel)
        # rarity: a soft glow of its color rising from the bottom, and a stroke of the color;
        # both get stronger on hover and when selected
        g = QLinearGradient(r.bottomLeft(), r.topLeft())
        low = QColor(rc)
        low.setAlpha(int(95 + 30 * hv + 55 * sel))
        mid = QColor(rc)
        mid.setAlpha(int(25 + 15 * hv))
        g.setColorAt(0, low)
        g.setColorAt(0.55 + 0.1 * hv, mid)
        g.setColorAt(1, base)
        p.setPen(Qt.NoPen)
        p.setBrush(base)
        p.drawRoundedRect(r, 10, 10)
        p.setBrush(g)
        p.drawRoundedRect(r, 10, 10)
        stroke = QColor(rc)
        stroke.setAlpha(int(150 + 60 * hv + 105 * sel) if sel < 1 else 255)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(stroke, 1.2 + 1.0 * sel))
        p.drawRoundedRect(r, 10, 10)
        art = QRectF(6, 6, r.width() - 12, r.height() - 36)
        if not self.picture.isNull():
            p.save()
            p.setOpacity(p.opacity() * self._pic)
            p.setClipRect(art.adjusted(-4, -4, 4, 0))
            draw_picture(p, self.picture, scaled(art, grow))
            p.restore()
        else:
            silhouette(p, art.adjusted(art.width() * 0.18, 8, -art.width() * 0.18, 0),
                       "#5A3424" if on else "#2E323A")
        if sel > 0.01:                           # selected: an ember check that pops in
            c = QRectF(r.right() - 22, 7, 15, 15)
            c = scaled(c, 0.4 + 0.6 * sel + 0.25 * sel * (1 - sel) * 4)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.EMBER))
            p.drawEllipse(c)
            if sel > 0.5:
                cx, cy = c.center().x(), c.center().y()
                p.setPen(QPen(QColor("#FFFFFF"), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPolyline([QPointF(cx - 3.5, cy), QPointF(cx - 0.5, cy + 3), QPointF(cx + 4.5, cy - 3)])
        f = QFont("Inter")
        f.setPixelSize(11)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT if on else theme.TEXT2))
        p.drawText(QRectF(6, r.height() - 30, r.width() - 12, 26), Qt.AlignCenter | Qt.TextWordWrap, self.text)


class CharactersPage(QWidget):
    export_clicked = Signal(dict, bool)    # operator, send to Blender
    queue_clicked = Signal(dict)           # operator (with the picked skin), for the export queue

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
        self.grid = FlowGrid(min_w=170)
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
        self.star = QPushButton()
        self.star.setCursor(Qt.PointingHandCursor)
        self.star.setFixedSize(36, 36)
        self.star.setIconSize(QSize(22, 22))
        self.star.setStyleSheet("QPushButton { border: none; background: transparent; }")
        self.star.clicked.connect(self._toggle_star)
        self.star.hide()
        nl = QHBoxLayout()
        nl.addWidget(self.name, 1)
        nl.addWidget(self.star, 0, Qt.AlignTop)
        sl.addLayout(nl)
        sl.addWidget(self.sub)
        sl.addWidget(label("SKIN", "lbl"))
        self.skin_box = QWidget()
        self.skin_lay = QGridLayout(self.skin_box)
        self.skin_lay.setContentsMargins(0, 0, 0, 0)
        self.skin_lay.setSpacing(8)
        self.skin_lay.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.skin_group = QButtonGroup(self)
        skins_scroll = QScrollArea()
        skins_scroll.setWidgetResizable(True)
        skins_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        skins_scroll.setFrameShape(QScrollArea.NoFrame)
        skins_scroll.setWidget(self.skin_box)
        skins_scroll.setMinimumHeight(SKIN_H + 4)
        sl.addWidget(skins_scroll, 1)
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
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(84)
        self.log.setPlaceholderText("Progress shows up here.")
        sl.addWidget(self.log)
        self.go = button("Export and send to Blender", "primary")
        self.only = button("Export only (.cast)")
        self.queue_btn = button("Add to queue")
        self.go.clicked.connect(lambda: self._export(True))
        self.only.clicked.connect(lambda: self._export(False))
        self.queue_btn.clicked.connect(lambda: self._export(None))
        sl.addWidget(self.go)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self.only, 1)
        row.addWidget(self.queue_btn, 1)
        sl.addLayout(row)
        outer.addWidget(side)
        self.set_busy(False)
        self.refresh()

    def _paint_star(self):
        on = bool(self.op) and favorites.is_favorite("operator:" + self.op["codename"])
        self.star.setIcon(icon("star", theme.EMBER if on else theme.MUTED, 22, theme.EMBER if on else "none"))
        self.star.setToolTip("Remove from favorites" if on else "Add to favorites")
        self.star.setVisible(bool(self.op))

    def _toggle_star(self):
        if self.op:
            favorites.toggle("operator:" + self.op["codename"])
            self._paint_star()
            for c in self.cards:
                c.update()

    def select_skin(self, skin):
        for b in self.skin_group.buttons():
            if b.property("skin") == skin:
                b.setChecked(True)

    def select(self, op):
        self.op = op
        self._paint_star()
        self.name.setText(op["name"])
        self.sub.setText(f"Operator  ·  {op['codename']}")
        for b in self.skin_group.buttons():
            self.skin_group.removeButton(b)
            b.deleteLater()
        for i, (sk, info) in enumerate(op["skins"].items()):
            b = SkinTile(sk, info)
            b.setChecked(i == 0)
            self.skin_group.addButton(b)
            self.skin_lay.addWidget(b, i // 3, i % 3)
            b.appear(i * 35)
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
            info = self.op["skins"].get(sk, {})
            op = dict(self.op, skin=sk, models=models, model_op=info.get("model_op"), skin_name=skin_label(sk, info))
            if send is None:
                self.queue_clicked.emit(op)
            else:
                self.export_clicked.emit(op, send)

    def set_busy(self, busy):
        ok = bool(self.op) and not busy
        self.go.setEnabled(ok)
        self.only.setEnabled(ok)
        self.queue_btn.setEnabled(bool(self.op))

    def reload_pictures(self):
        """After new icons were found or a skin was rendered."""
        for c in self.cards:
            c.load_picture()
        for b in self.skin_group.buttons():
            b.load_picture()

    def refresh(self):
        q = _norm(self.search.text().strip())
        shown = [c for c in self.cards if not q or q in _norm(c.op["name"]) or q in c.op["codename"]
                 or any(q in _norm(i.get("name") or "") for i in c.op["skins"].values())]
        # favorites first, the rest keep their order
        shown.sort(key=lambda c: not favorites.is_favorite("operator:" + c.op["codename"]))
        self.grid.set_items(shown)
