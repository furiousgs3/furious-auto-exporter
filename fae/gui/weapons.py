"""Weapons screen: search, class filters, weapon grid and the detail panel."""
import re
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QSize, QRectF
from PySide6.QtGui import QPainter, QPixmap, QColor, QLinearGradient, QIcon
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QScrollArea, QComboBox,
                               QButtonGroup, QPlainTextEdit, QLabel, QGridLayout, QPushButton)
from . import theme
from .widgets import label, title, button, icon, WeaponCard, FlowGrid, restyle, gun_outline, draw_picture, Animated, scaled
from ..names import _norm, matches
from ..partnames import pretty
from .. import camolib, thumbs, favorites

VERSION = re.compile(r"_v\d+$")

SLOT_NAMES = {"receiver": "Receiver", "barrel": "Barrel", "mag": "Magazine", "pgrip": "Grip", "stock": "Stock",
              "optic": "Optic", "muzzle": "Muzzle", "underbarrel": "Underbarrel", "handguard": "Handguard",
              "bolt": "Bolt", "laser": "Laser", "trigger": "Trigger"}
SLOT_ORDER = list(SLOT_NAMES)
CLASSES = {"All": "All", "Assault Rifle": "Assault", "SMG": "SMG", "Battle Rifle": "Battle", "LMG": "LMG",
           "Marksman Rifle": "Marksman", "Sniper Rifle": "Sniper", "Shotgun": "Shotgun", "Pistol": "Pistol"}
NO_PART = "None"


def display_name(w):
    n = w.get("name") or ""
    return n.replace(" (weapon)", "") or w["codename"]


class WeaponsPage(QWidget):
    selected = Signal(object)

    def _load(self, names):
        # only weapons with parts to export; named ones first
        self.weapons = sorted((dict(w, name=display_name(w)) for w in names.weapons.values() if w["attachments"]),
                              key=lambda w: (not names.weapons[w["codename"]].get("name"), w["class"], w["name"]))

    def reload(self, names):
        """Uses a newer name list (downloaded by the updater) without restarting."""
        self._load(names)
        old = {c.weapon["codename"]: c for c in self.cards}
        self.cards = []
        for w in self.weapons:
            c = old.pop(w["codename"], None)
            if c:
                c.weapon = w
            else:
                c = WeaponCard(w)
                self.card_group.addButton(c)
                c.clicked.connect(lambda _=False, c=c: self.selected.emit(c.weapon))
            self.cards.append(c)
        for c in old.values():
            c.hide()
        self.refresh()

    def __init__(self, names):
        super().__init__()
        self._load(names)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 0)
        lay.setSpacing(14)
        head = QHBoxLayout()
        head.addWidget(label("FIND A WEAPON", "lbl"))
        head.addStretch()
        self.count = label("", "muted")
        head.addWidget(self.count)
        lay.addLayout(head)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by in-game name or codename (Nightshade, spier9)")
        self.search.addAction(icon("search", theme.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh)
        lay.addWidget(self.search)

        chips = QHBoxLayout()
        chips.setSpacing(8)
        self.chip_group = QButtonGroup(self)
        present = {w["class"] for w in self.weapons}
        for c, short in CLASSES.items():
            if c != "All" and c not in present:
                continue
            b = button(short, "chip", checkable=True)
            b.setProperty("cls", c)
            b.setChecked(c == "All")
            self.chip_group.addButton(b)
            chips.addWidget(b)
        fav = button("", "chip", "star", checkable=True)
        fav.setToolTip("Your favorite weapons (star one in the panel on the right, or Ctrl+D in Ctrl+K)")
        fav.setProperty("cls", "fav")
        self.chip_group.addButton(fav)
        chips.addWidget(fav)
        chips.addStretch()
        self.chip_group.buttonClicked.connect(lambda _b: self.refresh())
        lay.addLayout(chips)

        self.grid = FlowGrid()
        self.cards = [WeaponCard(w) for w in self.weapons]
        self.card_group = QButtonGroup(self)
        for c in self.cards:
            self.card_group.addButton(c)
            c.clicked.connect(lambda _=False, c=c: self.selected.emit(c.weapon))
        self.scroll = scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 4, 24)
        hl.addWidget(self.grid)
        hl.addStretch()
        scroll.setWidget(holder)
        lay.addWidget(scroll, 1)
        self.empty = label("No weapon matches that search.", "muted")
        self.empty.hide()
        lay.addWidget(self.empty)
        self.refresh()

    def refresh(self):
        q = _norm(self.search.text().strip())
        cls = self.chip_group.checkedButton().property("cls") if self.chip_group.checkedButton() else "All"
        shown = [c for c in self.cards
                 if (cls == "All" or c.weapon["class"] == cls
                     or cls == "fav" and favorites.is_favorite("weapon:" + c.weapon["codename"]))
                 and (not q or matches(c.weapon, q))]
        self.grid.set_items(shown)
        self.empty.setVisible(not shown)
        self.count.setText(f"{len(shown)} of {len(self.cards)} weapons")

    def set_picture(self, codename, path):
        for c in self.cards:
            if c.weapon["codename"] == codename:
                c.set_picture(path)
                return c

    def refresh_cards(self):
        """Repaint (favorite stars) and re-filter."""
        for c in self.cards:
            c.update()
        if self.chip_group.checkedButton() and self.chip_group.checkedButton().property("cls") == "fav":
            self.refresh()

    def show_card(self, card):
        self.scroll.ensureWidgetVisible(card, 0, 40)

    def picture_of(self, codename):
        return next((c.picture for c in self.cards if c.weapon["codename"] == codename), QPixmap())

    def select_first(self):
        if self.cards:
            self.cards[0].setChecked(True)
            self.selected.emit(self.cards[0].weapon)


class Hero(Animated, QWidget):
    """Big weapon picture at the top of the detail panel; a new picture slides and fades in."""
    def __init__(self):
        super().__init__()
        self.picture = QPixmap()
        self.setFixedHeight(150)
        self._anim_init()

    def set_picture(self, pm):
        pm = pm or QPixmap()
        if pm.cacheKey() != self.picture.cacheKey():
            self.picture = pm
            if not pm.isNull():
                self.picture_in()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, QColor("#1B1E24"))
        g.setColorAt(1, QColor("#141619"))
        p.setPen(QColor("#262A31"))
        p.setBrush(g)
        p.drawRoundedRect(r, 14, 14)
        if not self.picture.isNull():
            p.save()
            p.setOpacity(self._pic)
            p.translate((1 - self._pic) * 18, 0)
            draw_picture(p, self.picture, scaled(r.adjusted(10, 8, -10, -8), 0.96 + 0.04 * self._pic + 0.02 * self._hv))
            p.restore()
        else:
            gun_outline(p, r.adjusted(40, 30, -40, -30), "#4A505A", 2)


class DetailPanel(QWidget):
    export_clicked = Signal(dict, str, bool, str)   # chosen parts, camo, send to Blender, blueprint ("v09")
    queue_clicked = Signal(dict, str, str)     # chosen parts, camo, blueprint

    def __init__(self):
        super().__init__()
        self.setObjectName("detail")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(400)
        self.weapon, self.combos = None, {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        top = QWidget()
        lay = QVBoxLayout(top)
        lay.setContentsMargins(24, 24, 18, 12)
        lay.setSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(top)
        outer.addWidget(scroll, 1)
        bottom = QWidget()
        blay = QVBoxLayout(bottom)
        blay.setContentsMargins(24, 8, 24, 24)
        blay.setSpacing(10)
        outer.addWidget(bottom)
        self.hero = Hero()
        lay.addWidget(self.hero)
        lay.addSpacing(4)
        self.name = title("Pick a weapon", 26)
        self.sub = label("", "muted")
        self.star = QPushButton()
        self.star.setCursor(Qt.PointingHandCursor)
        self.star.setFlat(True)
        self.star.setFixedSize(36, 36)
        self.star.setIconSize(QSize(22, 22))
        self.star.setStyleSheet("QPushButton { border: none; background: transparent; }")
        self.star.clicked.connect(self._toggle_star)
        self.star.hide()
        nl = QHBoxLayout()
        nl.setSpacing(6)
        nl.addWidget(self.name, 1)
        nl.addWidget(self.star, 0, Qt.AlignTop)
        lay.addLayout(nl)
        lay.addWidget(self.sub)
        lay.addSpacing(6)
        lay.addWidget(label("BLUEPRINT", "lbl"))
        self.bp = QComboBox()
        self.bp.setToolTip("Builds the weapon with the parts of one of its blueprints. "
                           "You can still change any part below.")
        self.bp.currentIndexChanged.connect(lambda _i: self._apply_blueprint())
        lay.addWidget(self.bp)
        lay.addSpacing(6)
        lay.addWidget(label("ATTACHMENTS", "lbl"))
        self.slots = QGridLayout()
        self.slots.setHorizontalSpacing(12)
        self.slots.setVerticalSpacing(6)
        self.slots.setColumnStretch(1, 1)
        lay.addLayout(self.slots)
        lay.addSpacing(6)
        lay.addWidget(label("CAMO", "lbl"))
        self.camo = QComboBox()
        self.camo.setToolTip("Camos you exported with Saluki (camos folder). Applied in Blender.")
        lay.addWidget(self.camo)
        lay.addStretch()
        lay = blay

        steps = QHBoxLayout()
        self.step_labels = []
        for t in ("1 Load", "2 Export in Saluki", "3 Merge", "4 Blender"):
            l = label(t, "muted")
            self.step_labels.append(l)
            steps.addWidget(l)
            steps.addStretch()
        steps.takeAt(steps.count() - 1)
        lay.addLayout(steps)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(84)
        self.log.setPlaceholderText("Progress shows up here.")
        lay.addWidget(self.log)
        self.go = button("Export and send to Blender", "primary")
        self.only = button("Export only (.cast)")
        self.queue_btn = button("Add to queue")
        self.queue_btn.setToolTip("Line up several weapons and skins, then export them all in one Saluki session")
        self.go.clicked.connect(lambda: self._export(True))
        self.only.clicked.connect(lambda: self._export(False))
        self.queue_btn.clicked.connect(lambda: self.weapon and self.queue_clicked.emit(
            self.chosen(), self.camo.currentData() or "", self.bp.currentData() or ""))
        lay.addWidget(self.go)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self.only, 1)
        row.addWidget(self.queue_btn, 1)
        lay.addLayout(row)
        self.set_busy(False)
        self.go.setEnabled(False)
        self.only.setEnabled(False)
        self.queue_btn.setEnabled(False)

    def set_camos(self, folder):
        cur = self.camo.currentData()
        self.camo.clear()
        self.camo.addItem("No camo", "")
        names = [p.name for p in Path(folder).iterdir() if p.is_dir()] if Path(folder).is_dir() else []
        known = camolib.names()
        # camos with their in-game name first, alphabetical; then the rest by codename
        names.sort(key=lambda n: (n not in known, camolib.pretty(n).lower() if n in known else n))
        for n in names:
            gi = camolib.game_icon(n)
            if gi:
                self.camo.addItem(QIcon(gi), camolib.pretty(n), n)   # QIcon reads the file only when shown
            else:
                self.camo.addItem(camolib.pretty(n), n)
            self.camo.setItemData(self.camo.count() - 1, n, Qt.ToolTipRole)
        i = self.camo.findData(cur)
        self.camo.setCurrentIndex(max(i, 0))

    starred = Signal()

    def _paint_star(self):
        on = bool(self.weapon) and favorites.is_favorite("weapon:" + self.weapon["codename"])
        self.star.setIcon(icon("star", theme.EMBER if on else theme.MUTED, 22, theme.EMBER if on else "none"))
        self.star.setToolTip("Remove from favorites" if on else "Add to favorites")
        self.star.setVisible(bool(self.weapon))

    def _toggle_star(self):
        if self.weapon:
            favorites.toggle("weapon:" + self.weapon["codename"])
            self._paint_star()
            self.starred.emit()

    def show_weapon(self, w, picture=None):
        self.weapon = w
        self._paint_star()
        self.base_picture = picture
        self.hero.set_picture(picture)
        self.name.setText(w["name"])
        self.sub.setText(f"{w['class']}  ·  {w['codename']}")
        while self.slots.count():
            it = self.slots.takeAt(0)
            it.widget() and it.widget().deleteLater()
        self.combos = {}
        slots = sorted((s for s in w["attachments"] if s != "other"),
                       key=lambda s: SLOT_ORDER.index(s) if s in SLOT_ORDER else 99)
        # Conversion kits: a receiver variant like rec_5x28 brings its own parts (mag_5x28,
        # ubgrp_5x28...). Those parts only fit that receiver, so they are offered only with it.
        recs = w["attachments"].get("receiver", [])
        self.kits = {r.split("_", 1)[1] for r in recs if "_" in r}
        for row, slot in enumerate(slots):
            cb = QComboBox()
            self.combos[slot] = cb
            self.slots.addWidget(label(SLOT_NAMES.get(slot, slot.title()), "muted"), row, 0)
            self.slots.addWidget(cb, row, 1)
        if "receiver" in self.combos:
            cb = self.combos["receiver"]
            for p in recs:
                cb.addItem(pretty(p), p)
                cb.setItemData(cb.count() - 1, p, Qt.ToolTipRole)
            cb.currentIndexChanged.connect(lambda _i: self._fill_parts())
        self._fill_parts()
        bps = w.get("blueprint_parts") or {}
        self.bp.blockSignals(True)
        self.bp.clear()
        self.bp.addItem("Base weapon (pick the parts)", "")
        named = w.get("blueprint_names") or {}
        order = sorted(bps, key=lambda v: (v not in named, (named.get(v) or {}).get("name", ""), int(v[1:])))
        for v in order:
            nm = named.get(v)
            self.bp.addItem(f"{nm['name']}  ·  {nm['rarity']}" if nm else f"Blueprint {v[1:].lstrip('0') or '0'}", v)
            ic = thumbs.blueprint_icon(w["codename"], v)
            if ic:
                self.bp.setItemIcon(self.bp.count() - 1, QIcon(ic))
            self.bp.setItemData(self.bp.count() - 1, "Parts: " + ", ".join(pretty(VERSION.sub("", m)) for m in bps[v].values()),
                                Qt.ToolTipRole)
        self.bp.setEnabled(bool(bps))
        self.bp.blockSignals(False)
        self.go.setEnabled(not self._busy)
        self.only.setEnabled(not self._busy)
        self.queue_btn.setEnabled(True)

    def _kit_of(self, part):
        part = VERSION.sub("", part)
        return next((k for k in self.kits if part.endswith("_" + k)), None)

    def _fill_parts(self):
        """Fills every slot but the receiver with the parts that fit the chosen receiver."""
        rec = self.combos["receiver"].currentData() if "receiver" in self.combos else ""
        kit = self._kit_of(rec or "")
        for slot, cb in self.combos.items():
            if slot == "receiver":
                continue
            parts = [p for p in self.weapon["attachments"][slot] if self._kit_of(p) in (None, kit)]
            cb.blockSignals(True)
            cb.clear()
            cb.addItem(NO_PART, "")
            for p in parts:
                cb.addItem(pretty(p), p)
                cb.setItemData(cb.count() - 1, p, Qt.ToolTipRole)
                ic = thumbs.icon(f"att_{self.weapon['codename']}_{p}_v0", f"att_{self.weapon['codename']}_{p}")
                if ic:
                    cb.setItemIcon(cb.count() - 1, QIcon(ic))
            kit_parts = [p for p in parts if kit and self._kit_of(p) == kit]
            pick = kit_parts[0] if kit_parts else next((p for p in parts if self._kit_of(p) is None), None)
            cb.setCurrentIndex(parts.index(pick) + 1 if pick else 0)
            cb.blockSignals(False)

    def _apply_blueprint(self):
        """Puts the blueprint's parts in every slot. Slots the blueprint leaves alone keep the base part."""
        v = self.bp.currentData()
        ic = thumbs.blueprint_icon(self.weapon["codename"], v) if v else None
        self.hero.set_picture(QPixmap(ic) if ic else getattr(self, "base_picture", None))
        parts = (self.weapon.get("blueprint_parts") or {}).get(v) if v else None
        if not parts:
            self._fill_parts()
            return
        rec = parts.get("receiver")
        if rec and "receiver" in self.combos:
            self._select(self.combos["receiver"], rec, signals=False)
        self._fill_parts()
        kit = self._kit_of(rec or "")
        for slot, cb in self.combos.items():
            if slot == "receiver":
                continue
            if slot in parts:
                self._select(cb, parts[slot])
            elif kit and self._kit_of(cb.currentData() or "") != kit:
                cb.setCurrentIndex(0)   # a conversion kit brings its own part (e.g. no separate barrel)

    def _select(self, cb, model, signals=True):
        """Selects a part; a blueprint version of it (barhvy_v08) is added as its own entry."""
        base = VERSION.sub("", model)
        data = base if model.endswith("_v0") else model
        i = cb.findData(data)
        if i < 0:
            cb.blockSignals(True)
            cb.addItem(f"{pretty(base)}  ·  blueprint", data)
            cb.setItemData(cb.count() - 1, model, Qt.ToolTipRole)
            cb.blockSignals(False)
            i = cb.count() - 1
        cb.blockSignals(not signals)
        cb.setCurrentIndex(i)
        cb.blockSignals(False)

    def chosen(self):
        return {s: cb.currentData() for s, cb in self.combos.items() if cb.currentData()}

    def _export(self, send):
        if self.weapon:
            self.export_clicked.emit(self.chosen(), self.camo.currentData() or "", send, self.bp.currentData() or "")

    def set_busy(self, busy):
        self._busy = busy
        ok = bool(self.weapon) and not busy
        self.go.setEnabled(ok)
        self.only.setEnabled(ok)
        self.queue_btn.setEnabled(bool(self.weapon))
        self.go.setText("Working..." if busy else "Export and send to Blender")

    def set_step(self, i, loaded=True):
        """i = current step (0..4). Steps before it turn green, the current one amber."""
        for n, l in enumerate(self.step_labels):
            color = theme.OK if n < i or (n == 0 and loaded) else theme.WAIT if n == i else theme.MUTED
            l.setStyleSheet(f"color: {color}; font-size: 12px;")

    def add_log(self, text):
        self.log.appendPlainText(text)
