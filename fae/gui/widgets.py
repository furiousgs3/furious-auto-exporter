"""Small reusable widgets: icons, logo, status pills, weapon cards, flow grid."""
from PySide6.QtCore import Qt, QByteArray, QRectF, QSize, Signal, QPointF, QVariantAnimation, QEasingCurve, QTimer
from PySide6.QtGui import QPainter, QPixmap, QIcon, QColor, QPen, QPainterPath, QFont, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QPushButton, QLabel, QWidget, QGridLayout, QFrame, QSizePolicy, QStackedWidget,
                               QGraphicsOpacityEffect)
from . import theme
from ..favorites import is_favorite

ICONS = {
    "weapons": '<path d="M2 10h15l2-2h3v4h-6l-2 2H9l-2 5H4l1-5H2z"/>',
    "camos": '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M3 15l5-5 4 4 3-3 6 6"/>',
    "characters": '<circle cx="12" cy="7" r="4"/><path d="M4 21c1-5 4-7 8-7s7 2 8 7"/>',
    "exports": '<path d="M3 7h6l2 2h10v10H3z"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    "guide": '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19V5M8 7h7M8 11h5"/>',
    "language": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.5 3.8 5.5 3.8 9s-1.3 6.5-3.8 9c-2.5-2.5-3.8-5.5-3.8-9S9.5 5.5 12 3z"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    "folder": '<path d="M3 7h6l2 2h10v10H3z"/>',
    "maps": '<path d="M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z"/><path d="M9 3v15M15 6v15"/>',
    "studio": '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
    "check": '<path d="M5 12l5 5 9-10"/>',
    "star": '<path d="M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.8 6.6 19.7l1.1-6.1L3.2 9.4l6.1-.8z"/>',
}
GUN_BODY = [(8, 14), (72, 14), (77, 10), (101, 10), (101, 14), (111, 14), (111, 20), (82, 20), (78, 24),
            (54, 24), (49, 36), (38, 36), (41, 24), (24, 24), (19, 30), (8, 30)]
GUN_TRIGGER = [(54, 24), (56, 30), (64, 30)]


def icon(name, color=theme.TEXT2, size=18, fill="none") -> QIcon:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="{fill}" stroke="{color}" '
           f'stroke-width="2" stroke-linejoin="round" stroke-linecap="round">{ICONS[name]}</svg>')
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    return QIcon(pm)


def app_icon() -> QIcon:
    """Window/taskbar icon built from the PNG sizes (Qt's .ico reader skips PNG-packed entries)."""
    ic = QIcon()
    for n in (16, 24, 32, 48, 64, 128, 256, 512):
        ic.addFile(theme.asset("logo", f"mark-{n}.png"), QSize(n, n))
    return ic


def logo_pixmap(size, dpr=2.0) -> QPixmap:
    src = 512 if size * dpr > 128 else 128 if size * dpr > 64 else 64
    pm = QPixmap(theme.asset("logo", f"mark-{src}.png"))
    pm = pm.scaled(int(size * dpr), int(size * dpr), Qt.KeepAspectRatio, Qt.SmoothTransformation)
    pm.setDevicePixelRatio(dpr)
    return pm


def label(text, role=None, wrap=False) -> QLabel:
    l = QLabel(text)
    if role:
        l.setProperty("role", role)
    l.setWordWrap(wrap)
    return l


def title(text, size=17) -> QLabel:
    l = QLabel(text)
    l.setStyleSheet(f'font-family: "Space Grotesk"; font-size: {size}px; font-weight: 700;')
    l.setWordWrap(size >= 24)
    return l


def button(text, kind=None, icon_name=None, checkable=False) -> QPushButton:
    b = QPushButton(text)
    if kind:
        b.setProperty("kind", kind)
    if icon_name:
        b.setIcon(icon(icon_name))
        b.setIconSize(QSize(18, 18))
    b.setCheckable(checkable)
    b.setCursor(Qt.PointingHandCursor)
    return b


def card() -> QFrame:
    f = QFrame()
    f.setProperty("role", "card")
    return f


def restyle(w):
    w.style().unpolish(w)
    w.style().polish(w)


class StatusPill(QPushButton):
    """Header status: colored dot + text. Clickable (e.g. to load the game files)."""
    def __init__(self, text):
        super().__init__()
        self.setProperty("kind", "pill")
        self.setCursor(Qt.PointingHandCursor)
        self.set(text, theme.MUTED)

    def set(self, text, color):
        self._color = QColor(color)
        self.setText("     " + text)
        self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(self._color)
        p.drawEllipse(QPointF(16, self.height() / 2), 4, 4)


CARD_H = 172


def gun_outline(p, area, color, width=1.7):
    """Draws the generic gun line drawing centered in area (QRectF)."""
    p.save()
    s = min(area.width() / 120, area.height() / 40)
    p.translate(area.x() + (area.width() - 120 * s) / 2, area.y() + (area.height() - 40 * s) / 2)
    p.scale(s, s)
    path = QPainterPath()
    for pts, close in ((GUN_BODY, True), (GUN_TRIGGER, False)):
        path.moveTo(*pts[0])
        for pt in pts[1:]:
            path.lineTo(*pt)
        if close:
            path.closeSubpath()
    p.setPen(QPen(QColor(color), width / s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.restore()


def draw_picture(p, pm, area):
    """Draws pm scaled to fit area, centered, smooth."""
    if pm.isNull():
        return
    s = min(area.width() / pm.width(), area.height() / pm.height())
    w, h = pm.width() * s, pm.height() * s
    target = QRectF(area.x() + (area.width() - w) / 2, area.y() + (area.height() - h) / 2, w, h)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawPixmap(target, pm, QRectF(pm.rect()))


class Animated:
    """Small motion for painted cards: hover (0..1), selection (0..1) and an entrance (0..1)
    that fades the card in while it rises a few pixels. Call _anim_init() in __init__."""
    def _anim_init(self):
        self._hv, self._sel, self._ap, self._pic = 0.0, 0.0, 1.0, 1.0
        self._anims = {}
        if hasattr(self, "toggled"):
            self.toggled.connect(lambda on: self._animate("_sel", 1.0 if on else 0.0, 220))

    def _animate(self, attr, end, ms, start=None, easing=QEasingCurve.OutCubic):
        a = self._anims.get(attr)
        if a is None:
            a = QVariantAnimation(self)
            a.valueChanged.connect(lambda v, attr=attr: (setattr(self, attr, float(v)), self.update()))
            self._anims[attr] = a
        a.stop()
        a.setDuration(ms)
        a.setEasingCurve(easing)
        a.setStartValue(float(getattr(self, attr) if start is None else start))
        a.setEndValue(float(end))
        a.start()

    def enterEvent(self, e):
        self._animate("_hv", 1.0, 160)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._animate("_hv", 0.0, 220)
        super().leaveEvent(e)

    def appear(self, delay=0):
        """Entrance when the card (re)appears in a grid."""
        self._ap = 0.0
        self.update()
        QTimer.singleShot(int(delay), lambda: self._animate("_ap", 1.0, 320, start=0.0))

    def picture_in(self):
        """Fades a newly set picture in."""
        self._animate("_pic", 1.0, 380, start=0.0)

    def _begin(self, p):
        """Applies the entrance (opacity + rise) to a painter. Returns the hover-scaled factor."""
        p.setOpacity(self._ap)
        p.translate(0, (1 - self._ap) * 10)
        return 1 + 0.035 * self._hv


def draw_star(p, center, r, color):
    """Small filled star (favorites)."""
    import math
    path = QPainterPath()
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pt = QPointF(center.x() + rr * math.cos(a), center.y() + rr * math.sin(a))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawPath(path)
    p.restore()


def lerp_color(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t), int(a.alpha() + (b.alpha() - a.alpha()) * t))


def scaled(area, f):
    """area grown by factor f around its center."""
    dw, dh = area.width() * (f - 1) / 2, area.height() * (f - 1) / 2
    return area.adjusted(-dw, -dh, dw, dh)


class WeaponCard(Animated, QPushButton):
    """Grid tile: weapon picture (or a line drawing), real name, class and codename."""
    def __init__(self, weapon):
        super().__init__()
        self.weapon = weapon
        self.picture = QPixmap()
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(200, CARD_H)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(CARD_H)
        self.setProperty("kind", "card")
        self.setToolTip(weapon["codename"])
        self._anim_init()

    def set_picture(self, path):
        old = self.picture.cacheKey() if not self.picture.isNull() else None
        self.picture = QPixmap(path) if path else QPixmap()
        if not self.picture.isNull() and old != self.picture.cacheKey():
            self.picture_in()
        self.update()

    def sizeHint(self):
        return QSize(220, CARD_H)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        grow = self._begin(p)
        on, hv, sel = self.isChecked(), self._hv, self._sel
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        border = lerp_color(lerp_color("#262A31", "#4A505A", hv), theme.EMBER, sel)
        p.setPen(QPen(border, 1 + 0.5 * sel))
        p.setBrush(lerp_color(lerp_color(theme.CARD, "#1C1F25", hv), theme.PANEL, sel))
        p.drawRoundedRect(r, 12, 12)
        # picture area with a soft ember glow that grows on hover and on the selected card
        area = QRectF(10, 10, r.width() - 20, CARD_H - 74)
        glow = max(22 * hv, 46 * sel)
        if glow > 0.5:
            g = QRadialGradient(area.center(), area.width() * (0.5 + 0.08 * hv))
            g.setColorAt(0, QColor(255, 90, 31, int(glow)))
            g.setColorAt(1, QColor(255, 90, 31, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawRoundedRect(area, 8, 8)
        if not self.picture.isNull():
            p.save()
            p.setOpacity(p.opacity() * self._pic)
            draw_picture(p, self.picture, scaled(area.adjusted(4, 2, -4, -2), grow))
            p.restore()
        else:
            gun_outline(p, area.adjusted(10, 12, -10, -12), theme.EMBER if on else "#5B6069")
        p.setPen(QColor(theme.TEXT))
        p.setFont(theme.title_font(16))
        p.drawText(QRectF(14, CARD_H - 62, r.width() - 28, 24), Qt.AlignLeft | Qt.AlignVCenter,
                   self.weapon.get("name") or self.weapon["codename"])
        f = QFont("Inter")
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(14, CARD_H - 36, r.width() - 28, 20), Qt.AlignLeft | Qt.AlignVCenter, self.weapon["class"])
        f2 = QFont("Consolas")
        f2.setPixelSize(12)
        p.setFont(f2)
        p.drawText(QRectF(14, CARD_H - 36, r.width() - 28, 20), Qt.AlignRight | Qt.AlignVCenter, self.weapon["codename"])
        if is_favorite("weapon:" + self.weapon["codename"]):
            draw_star(p, QPointF(r.width() - 20, 22), 8, theme.EMBER)


class FlowGrid(QWidget):
    """Grid that picks its column count from its width."""
    def __init__(self, min_w=210, spacing=12):
        super().__init__()
        self.min_w, self.items = min_w, []
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(spacing)
        self._cols = 0

    def set_items(self, widgets):
        for w in self.items:
            self.grid.removeWidget(w)
            w.setParent(None)
        self.items = list(widgets)
        self._cols = 0
        self._relayout()
        for i, w in enumerate(self.items[:40]):     # cards come in one after another
            if hasattr(w, "appear"):
                w.appear(i * 18)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._relayout()

    def _relayout(self):
        cols = max(1, (self.width() + self.grid.spacing()) // (self.min_w + self.grid.spacing()))
        if cols == self._cols and all(self.grid.indexOf(w) >= 0 for w in self.items):
            return
        self._cols = cols
        for w in self.items:
            self.grid.removeWidget(w)
        for i, w in enumerate(self.items):
            self.grid.addWidget(w, i // cols, i % cols)
        for c in range(8):
            self.grid.setColumnStretch(c, 1 if c < cols else 0)
        self.grid.setRowStretch(len(self.items) // cols + 1, 1)


class FadeStack(QStackedWidget):
    """QStackedWidget whose pages fade in when shown."""
    def __init__(self):
        super().__init__()
        self._fade = QVariantAnimation(self)
        self._fade.setDuration(240)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.valueChanged.connect(self._step)
        self._fade.finished.connect(self._done)
        self._effect = None

    def setCurrentIndex(self, i):
        if i == self.currentIndex():
            return
        super().setCurrentIndex(i)
        self._start()

    def setCurrentWidget(self, w):
        if w is self.currentWidget():
            return
        super().setCurrentWidget(w)
        self._start()

    def _start(self):
        self._done()
        w = self.currentWidget()
        if w is None:
            return
        self._effect = QGraphicsOpacityEffect(w)
        self._effect.setOpacity(0.0)
        w.setGraphicsEffect(self._effect)
        self._fade.stop()
        self._fade.start()

    def _step(self, v):
        if self._effect is not None:
            try:
                self._effect.setOpacity(float(v))
            except RuntimeError:
                self._effect = None

    def _done(self):
        # the effect costs a repaint per frame: remove it as soon as the page is fully shown
        if self._effect is not None:
            try:
                w = self._effect.parent()
                if w is not None:
                    w.setGraphicsEffect(None)
            except RuntimeError:
                pass
            self._effect = None
