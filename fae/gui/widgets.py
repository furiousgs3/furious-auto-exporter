"""Small reusable widgets: icons, logo, status pills, weapon cards, flow grid."""
from PySide6.QtCore import Qt, QByteArray, QRectF, QSize, Signal, QPointF
from PySide6.QtGui import QPainter, QPixmap, QIcon, QColor, QPen, QPainterPath, QFont, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QPushButton, QLabel, QWidget, QGridLayout, QFrame, QSizePolicy
from . import theme

ICONS = {
    "weapons": '<path d="M2 10h15l2-2h3v4h-6l-2 2H9l-2 5H4l1-5H2z"/>',
    "camos": '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M3 15l5-5 4 4 3-3 6 6"/>',
    "characters": '<circle cx="12" cy="7" r="4"/><path d="M4 21c1-5 4-7 8-7s7 2 8 7"/>',
    "exports": '<path d="M3 7h6l2 2h10v10H3z"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    "folder": '<path d="M3 7h6l2 2h10v10H3z"/>',
    "check": '<path d="M5 12l5 5 9-10"/>',
}
GUN_BODY = [(8, 14), (72, 14), (77, 10), (101, 10), (101, 14), (111, 14), (111, 20), (82, 20), (78, 24),
            (54, 24), (49, 36), (38, 36), (41, 24), (24, 24), (19, 30), (8, 30)]
GUN_TRIGGER = [(54, 24), (56, 30), (64, 30)]


def icon(name, color=theme.TEXT2, size=18) -> QIcon:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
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


class WeaponCard(QPushButton):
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
        self._hover = False

    def set_picture(self, path):
        self.picture = QPixmap(path) if path else QPixmap()
        self.update()

    def sizeHint(self):
        return QSize(220, CARD_H)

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
        # picture area with a soft ember glow on the selected card
        area = QRectF(10, 10, r.width() - 20, CARD_H - 74)
        if on or self._hover:
            g = QRadialGradient(area.center(), area.width() * 0.55)
            g.setColorAt(0, QColor(255, 90, 31, 46 if on else 22))
            g.setColorAt(1, QColor(255, 90, 31, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawRoundedRect(area, 8, 8)
        if not self.picture.isNull():
            draw_picture(p, self.picture, area.adjusted(4, 2, -4, -2))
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
