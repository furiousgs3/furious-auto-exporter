"""Studio screen: put together a first-person scene (weapon + camo + arms + pose + camera + look)
and send it to Blender or render it straight to a picture or a video."""
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QPixmap, QIcon, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QDoubleSpinBox, QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QCheckBox, QLabel,
                               QPlainTextEdit, QScrollArea, QProgressBar, QSizePolicy, QButtonGroup, QSlider,
                               QFileDialog, QDialog, QListWidget, QListWidgetItem, QDialogButtonBox, QGridLayout)
from . import theme
from .widgets import label, title, button
from .. import history, studio, camolib, compose


class Preview(QLabel):
    """The last render, scaled to fit."""
    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(320, 220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setStyleSheet(f"background: {theme.CARD}; border: 1px solid {theme.LINE2}; border-radius: 12px; "
                           f"color: {theme.MUTED};")
        self._pm = QPixmap()
        self.setText("Your render shows up here")

    def show_file(self, path):
        self._pm = QPixmap(str(path))
        self._fit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def _fit(self):
        if self._pm.isNull():
            return
        self.setPixmap(self._pm.scaled(self.width() - 16, self.height() - 16, Qt.KeepAspectRatio,
                                       Qt.SmoothTransformation))


class StudioPage(QWidget):
    build_clicked = Signal(dict)            # studio message for Blender
    render_clicked = Signal(dict, str, bool)   # message, output file, video
    series_clicked = Signal(list, bool)        # [(message, output file)], video
    share_clicked = Signal(str, bool)          # file, pick a new Discord channel first
    weapon_files_wanted = Signal(str)          # codename: load its game files so Saluki lists its animations

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.last_out = None
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # left: the choices
        form = QWidget()
        form.setObjectName("detail")
        form.setAttribute(Qt.WA_StyledBackground, True)
        form.setFixedWidth(400)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFixedWidth(400)
        scroll.setWidget(form)
        lay = QVBoxLayout(form)
        lay.setContentsMargins(24, 24, 18, 24)
        lay.setSpacing(8)
        lay.addWidget(title("Studio", 26))
        lay.addWidget(label("First-person scenes from what you already exported: pick the pieces, "
                            "then open them in Blender or render straight away.", "muted", wrap=True))
        lay.addSpacing(8)

        self.subject = self._combo(lay, "SHOT", "First person: arms and weapon from the eye. Full character: the "
                                   "operator's whole body holding the weapon in the same pose.")
        self.subject.addItem("First person", "fpp")
        self.subject.addItem("Full character", "character")
        self.weapon = self._combo(lay, "WEAPON", "Merged weapons from your Exports library")
        self.camo = self._combo(lay, "CAMO", "Camos you exported with Saluki")
        self.op_caption = label("OPERATOR", "lbl")
        self.operator = QComboBox()
        self.operator.setToolTip("Skins from your Exports library (body and head)")
        lay.addWidget(self.op_caption)
        lay.addWidget(self.operator)
        self.stance_caption = label("STANCE", "lbl")
        self.stance = QComboBox()
        self.stance.setToolTip("How the operator stands: the arms and weapon keep the pose you pick below")
        for key, text in studio.STANCES:
            self.stance.addItem(text, key)
        lay.addWidget(self.stance_caption)
        lay.addWidget(self.stance)
        self.arms = self._combo(lay, "ARMS", "First-person arms: an operator's rex_vm_arms_* or the default viewhands")
        self.pose = self._combo(lay, "POSE", "The weapon's animations you exported with Saluki")
        self.pose_hint = label("", "muted", wrap=True)
        lay.addWidget(self.pose_hint)
        self.copy_search = button("Get its animations from Saluki")
        self.copy_search.clicked.connect(self._copy_search)
        lay.addWidget(self.copy_search)
        self.camera = self._combo(lay, "CAMERA", "Furious FPP: your own first-person setup. Game view: from the eye like in "
                                  "the game. Showcase: weapon on the right, room on the left for a face or title.")
        for key, text in studio.CAMERAS:
            self.camera.addItem(text, key)
        self.look = self._combo(lay, "LIGHT", "Furious look: sky HDRI, key and white rim light, Filmic High Contrast. "
                                 "Studio dark: black background with key, rim and fill lights")
        self._fill_looks()
        self.camo_anim = QCheckBox("Animated camo in videos")
        self.camo_anim.setToolTip("Mastery camos shimmer like in game. A still pose becomes a 3 second clip.")
        self.camo_anim.setChecked(True)
        lay.addWidget(self.camo_anim)

        self.bg = self._combo(lay, "BACKGROUND", "A picture behind the weapon (a map screenshot, a wallpaper...). "
                                                 "Put your pictures in the backgrounds folder or choose one.")
        self.bg.activated.connect(self._bg_picked)
        self.map = self._combo(lay, "LOCATION", "Put the weapon or operator inside a map you exported in Maps. "
                                               "It stands where the map's camera stands, looking the same way.")
        self.map.currentIndexChanged.connect(self._map_changed)

        self.tune_btn = button("Fine-tune camera and fingers", "chip", checkable=True)
        lay.addWidget(self.tune_btn)
        self.tune = QWidget()
        grid = QGridLayout(self.tune)
        grid.setContentsMargins(0, 4, 0, 4)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(2)
        self.sliders = {}
        for row_i, (key, text, lo, hi, tip) in enumerate((
                ("forward", "Closer / farther", -30, 30, "cm toward the weapon (+) or back (-)"),
                ("side", "Left / right", -30, 30, "cm to the right (+) or left (-)"),
                ("up", "Up / down", -30, 30, "cm up (+) or down (-)"),
                ("pitch", "Tilt", -30, 30, "degrees up (+) or down (-)"),
                ("yaw", "Turn", -30, 30, "degrees to the right (+) or left (-)"),
                ("roll", "Roll", -30, 30, "degrees, tilts the picture"),
                ("zoom", "Zoom %", 50, 200, "lens zoom, 100 = as built"),
                ("fl", "Left fingers", -30, 30, "close (+) or open (-) the left hand, degrees per joint"),
                ("fr", "Right fingers", -30, 30, "close (+) or open (-) the right hand, degrees per joint"))):
            name = QLabel(text)
            name.setToolTip(tip)
            sl = QSlider(Qt.Horizontal)
            sl.setRange(lo, hi)
            sl.setValue(100 if key == "zoom" else 0)
            val = QLabel(str(sl.value()))
            val.setFixedWidth(34)
            sl.valueChanged.connect(lambda v, l=val: l.setText(str(v)))
            grid.addWidget(name, row_i, 0)
            grid.addWidget(sl, row_i, 1)
            grid.addWidget(val, row_i, 2)
            self.sliders[key] = sl
        reset = button("Reset")
        reset.clicked.connect(lambda: [sl.setValue(100 if k == "zoom" else 0) for k, sl in self.sliders.items()])
        grid.addWidget(reset, len(self.sliders), 1)
        lay.addWidget(self.tune)
        self.tune.hide()
        self.tune_btn.toggled.connect(self.tune.setVisible)

        lay.addWidget(label("FORMAT", "lbl"))
        row = QHBoxLayout()
        row.setSpacing(6)
        self.aspect = QButtonGroup(self)
        for i, a in enumerate(studio.ASPECTS):
            b = button(a, "chip", checkable=True)
            b.setToolTip({"16:9": "YouTube / wallpaper", "9:16": "Reels, TikTok, Shorts", "1:1": "Square post",
                          "4:5": "Instagram portrait"}[a])
            self.aspect.addButton(b, i)
            row.addWidget(b)
            b.setChecked(i == 0)
        row.addStretch()
        lay.addLayout(row)
        self.transparent = QCheckBox("Transparent background (PNG)")
        self.transparent.setChecked(True)
        lay.addWidget(self.transparent)
        self.quality = self._combo(lay, "QUALITY", "Preview renders fast with Eevee; Final uses Cycles with 256 samples")
        self.quality.addItem("Final (Cycles)", "final")
        self.quality.addItem("Draft (Cycles, 64 samples)", "draft")
        self.quality.addItem("Preview (Eevee, fast)", "fast")
        lay.addStretch()
        outer.addWidget(scroll)

        # right: preview, progress and actions
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(24, 24, 24, 24)
        rl.setSpacing(10)
        self.preview = Preview()
        rl.addWidget(self.preview, 1)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.hide()
        rl.addWidget(self.bar)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(84)
        self.log.setPlaceholderText("Progress shows up here.")
        rl.addWidget(self.log)
        btns = QHBoxLayout()
        btns.setSpacing(8)
        self.go = button("Open in Blender", "primary")
        self.go.setToolTip("Builds the scene in your linked Blender (or opens a new one) to tweak it by hand")
        self.shot = button("Render picture")
        self.shot.setToolTip("Renders in the background and saves a PNG in the renders folder")
        self.video = button("Render video")
        self.video.setToolTip("Renders the whole animation as an MP4 (for reels pick 9:16)")
        self.series_btn = button("Render series")
        self.series_btn.setToolTip("Several weapons and camos at once: one picture of each, same pose and camera")
        self.series_btn.clicked.connect(self._series)
        self.compare_btn = button("Compare camos")
        self.compare_btn.setToolTip("Pick several camos: a video that shows this weapon with each one, with its name")
        self.compare_btn.clicked.connect(self._compare)
        self.share = button("Share")
        self.share.setToolTip("Post the last render to your Discord channel")
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self.share)
        menu.addAction("Share to Discord", lambda: self.last_out and self.share_clicked.emit(self.last_out, False))
        menu.addAction("Change Discord channel...", lambda: self.last_out and self.share_clicked.emit(self.last_out, True))
        self.share.setMenu(menu)
        self.share.setEnabled(False)
        self.folder = button("", None, "folder")
        self.folder.setToolTip("Open the renders folder")
        self.go.clicked.connect(lambda: self._emit_build())
        self.shot.clicked.connect(lambda: self._emit_render(False))
        self.video.clicked.connect(lambda: self._emit_render(True))
        self.folder.clicked.connect(self._open_folder)
        btns.addWidget(self.go, 2)
        btns.addWidget(self.shot, 1)
        btns.addWidget(self.video, 1)
        rl.addLayout(btns)
        more = QHBoxLayout()
        more.setSpacing(8)
        more.addWidget(self.series_btn, 1)
        more.addWidget(self.compare_btn, 1)
        more.addWidget(self.share, 1)
        more.addWidget(self.folder)
        rl.addLayout(more)
        for b in (self.go, self.shot, self.video, self.series_btn, self.compare_btn, self.share):
            b.setMinimumHeight(44)
        outer.addWidget(right, 1)

        self.weapon.currentIndexChanged.connect(lambda _i: self._fill_poses())
        self.subject.currentIndexChanged.connect(lambda _i: self._subject_changed())
        self.operator.currentIndexChanged.connect(lambda _i: self._update_buttons())
        self._subject_changed()
        self.pose.currentIndexChanged.connect(lambda _i: self._update_buttons())

    # -- helpers ---------------------------------------------------------------------------
    def _combo(self, lay, caption, tip):
        lay.addSpacing(4)
        lay.addWidget(label(caption, "lbl"))
        c = QComboBox()
        c.setToolTip(tip)
        lay.addWidget(c)
        return c

    def character_mode(self):
        return self.subject.currentData() == "character"

    def _subject_changed(self):
        char = self.character_mode()
        for w in (self.op_caption, self.operator, self.stance_caption, self.stance):
            w.setVisible(char)
        self.camera.setEnabled(not char)
        if char:
            self._fpp_pose = self.pose.currentData()
            self._auto_aspect = self.aspect.checkedId() == 0
            if self._auto_aspect:
                self.aspect.button(3).setChecked(True)      # 4:5 suits a standing figure
        elif getattr(self, "_auto_aspect", False):
            self._auto_aspect = False
            if self.aspect.checkedId() == 3:
                self.aspect.button(0).setChecked(True)      # back to the first-person 16:9
        self._fill_poses()
        if not char and getattr(self, "_fpp_pose", None):
            i = self.pose.findData(self._fpp_pose)
            if i >= 0:
                self.pose.setCurrentIndex(i)

    def refresh(self):
        """Re-reads the library, camos, arms and animations (called when the page opens)."""
        export_dir = self.cfg.saluki_export_dir
        cur = self.weapon.currentData()
        self.weapon.blockSignals(True)
        self.weapon.clear()
        seen = set()
        for e in history.load():
            if e.get("kind") != "weapon" or not history.exists(e):
                continue
            path = e["files"][0]
            if path in seen:
                continue
            seen.add(path)
            self.weapon.addItem(e.get("name", "") + (f"  ·  {e['camo_name']}" if e.get("camo_name") else ""),
                                {"path": path, "codename": e.get("codename", ""), "camo": e.get("camo", "")})
        if cur:
            i = next((k for k in range(self.weapon.count()) if self.weapon.itemData(k)["path"] == cur["path"]), 0)
            self.weapon.setCurrentIndex(i)
        self.weapon.blockSignals(False)

        self._fill_looks()
        self._fill_backgrounds()
        self._fill_maps()
        cur = self.camo.currentData()
        self.camo.clear()
        self.camo.addItem("No camo", "")
        root = export_dir / "camos"
        names = camolib.list_camos(root) if root.is_dir() else []
        known = camolib.names()
        names.sort(key=lambda n: (n not in known, camolib.pretty(n).lower() if n in known else n))
        for n in names:
            gi = camolib.game_icon(n)
            if gi:
                self.camo.addItem(QIcon(gi), camolib.pretty(n), n)
            else:
                self.camo.addItem(camolib.pretty(n), n)
        self.camo.setCurrentIndex(max(0, self.camo.findData(cur)))

        cur = self.operator.currentData()
        self.operator.clear()
        for e in history.load():
            if e.get("kind") != "character" or not history.exists(e):
                continue
            body, head, arms = studio.character_parts(e.get("files", []))
            if body:
                self.operator.addItem(e.get("name", "") + (f"  ·  {e['detail']}" if e.get("detail") else ""),
                                      {"body": body, "head": head, "arms": arms})
        if not self.operator.count():
            self.operator.addItem("Export a skin first (Characters page)", None)
        i = next((k for k in range(self.operator.count()) if self.operator.itemData(k) == cur), 0)
        self.operator.setCurrentIndex(i)

        cur = self.arms.currentData()
        self.arms.clear()
        for text, path in studio.find_arms(export_dir):
            self.arms.addItem(text, path)
        if not self.arms.count():
            self.arms.addItem("No arms exported yet (search viewhands or rex_vm_arms in Saluki)", "")
        self.arms.setCurrentIndex(max(0, self.arms.findData(cur)))
        self._fill_poses()

    def _fill_poses(self):
        w = self.weapon.currentData()
        cur = self.pose.currentText()
        self.pose.clear()
        anims = studio.weapon_anims(self.cfg.saluki_export_dir, w["codename"]) if w else []
        if self.character_mode():               # saved poses are first-person only
            anims = [(t, p) for t, p in anims if not studio.is_custom_pose(p)]
        for text, path in anims:
            self.pose.addItem(text, path)
        self.pose.setCurrentIndex(max(0, self.pose.findText(cur)))
        if not w:
            self.pose_hint.setText("Export a weapon first (Weapons page); it shows up here.")
        elif not [p for _t, p in anims if not studio.is_custom_pose(p)]:
            self.pose_hint.setText("No animations for this weapon yet. In Saluki search "
                                   f"{studio.anim_search(w['codename'])}, select all and press Export Selected.")
        else:
            self.pose_hint.setText("")
        self.pose_hint.setVisible(bool(self.pose_hint.text()))
        self.copy_search.setVisible(bool(w) and not [p for _t, p in anims if not studio.is_custom_pose(p)])
        camo = (w or {}).get("camo")
        if camo:
            self.camo.setCurrentIndex(max(0, self.camo.findData(camo)))
        self._update_buttons()

    def _update_buttons(self):
        ok = bool(self.weapon.currentData() and self.arms.currentData() and self.pose.currentData())
        if self.character_mode():
            ok = ok and bool(self.operator.currentData())
        for b in (self.go, self.shot, self.video, self.series_btn, self.compare_btn):
            b.setEnabled(ok and not getattr(self, "_busy", False))
        still = ((self.pose.currentData() or "").endswith(studio.ADS) or "idle" in (self.pose.currentData() or "")
                 or studio.is_custom_pose(self.pose.currentData()))
        self.video.setToolTip("Pick a moving pose (reload, inspect, sprint...) for a video" if still
                              else "Renders the whole animation as an MP4 (for reels pick 9:16)")

    def set_busy(self, busy):
        self._busy = busy
        self.bar.setVisible(busy)
        self.bar.setValue(0)
        self._update_buttons()

    def _copy_search(self):
        w = self.weapon.currentData()
        if w:
            self.weapon_files_wanted.emit(w["codename"])   # the animations live in the weapon's fastfiles
            QGuiApplication.clipboard().setText(studio.anim_search(w["codename"]))
            self.log.appendPlainText("Copied: " + studio.anim_search(w["codename"]) + "\nIn Saluki paste it in the "
                                     "search box (press Load Game first if Saluki was already open), select all and press "
                                     "Export Selected. The poses show up here "
                                     "by themselves.")
            try:
                from .. import saluki
                saluki.open_saluki(self.cfg.saluki_exe)
            except Exception as e:                      # not on Windows, or Saluki missing
                self.log.appendPlainText(f"Could not open Saluki: {e}")

    def _fill_looks(self):
        cur = self.look.currentData()
        self.look.clear()
        for key, text in list(studio.LOOKS) + studio.presets():
            self.look.addItem(text, key)
        self.look.setCurrentIndex(max(0, self.look.findData(cur)))

    def _fill_backgrounds(self):
        cur = self.bg.currentData()
        self.bg.clear()
        self.bg.addItem("None (transparent or the look's sky)", "")
        for p in compose.list_backgrounds(self.cfg.saluki_export_dir):
            self.bg.addItem(p.stem, str(p))
        self.bg.addItem("Choose a picture...", "#pick")
        self.bg.setCurrentIndex(max(0, self.bg.findData(cur)))

    def _fill_maps(self):
        from .. import maps
        cur = self.map.currentData()
        self.map.blockSignals(True)
        self.map.clear()
        self.map.addItem("Studio (no map)", "")
        for _code, name, blend in maps.exported_maps(self.cfg):
            self.map.addItem(name, str(blend))
        self.map.setCurrentIndex(max(0, self.map.findData(cur)))
        self.map.blockSignals(False)
        self._map_changed()

    def _map_changed(self, _i=0):
        inside = bool(self.map.currentData())
        self.bg.setEnabled(not inside)
        if inside and self.transparent.isEnabled():
            self._was_transparent = self.transparent.isChecked()
            self.transparent.setChecked(False)
        elif not inside and not self.transparent.isEnabled():
            self.transparent.setChecked(getattr(self, "_was_transparent", True))
        self.transparent.setEnabled(not inside)

    def _bg_picked(self, _i):
        if self.bg.currentData() != "#pick":
            return
        path, _f = QFileDialog.getOpenFileName(self, "Background picture", "",
                                               "Pictures (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            self.bg.setCurrentIndex(0)
            return
        import shutil
        d = compose.backgrounds_dir(self.cfg.saluki_export_dir)
        d.mkdir(parents=True, exist_ok=True)
        dst = d / Path(path).name
        if Path(path).resolve() != dst.resolve():
            shutil.copy2(path, dst)
        self._fill_backgrounds()
        self.bg.setCurrentIndex(max(0, self.bg.findData(str(dst))))

    def message(self):
        m = self._base_message()
        v = {k: sl.value() for k, sl in self.sliders.items()}
        m["tweak"] = {k: v[k] for k in ("forward", "side", "up", "pitch", "yaw", "roll")}
        m["tweak"]["zoom"] = v["zoom"] / 100.0
        m["fingers"] = [v["fl"], v["fr"]]
        m["camo_anim"] = self.camo_anim.isChecked()
        m["background"] = self.bg.currentData() if self.bg.currentData() not in ("", "#pick", None) else ""
        if m["background"]:
            m["transparent"] = True
        if self.map.currentData():
            m["map"], m["background"], m["transparent"] = self.map.currentData(), "", False
        m["pose_label"] = self.pose.currentText()
        return m

    def _base_message(self):
        w = self.weapon.currentData()
        aspect = studio.ASPECTS[max(0, self.aspect.checkedId())]
        if self.character_mode():
            op = self.operator.currentData()
            return studio.character_msg(op["body"], op["head"], op.get("arms") or self.arms.currentData(),
                                        w["path"], self.pose.currentData(), self.camo.currentData() or "",
                                        self.look.currentData(), aspect, self.transparent.isChecked(),
                                        self.quality.currentData(), stance=self.stance.currentData())
        return studio.studio_msg(self.arms.currentData(), w["path"], self.pose.currentData(),
                                 self.camo.currentData() or "", self.camera.currentData(), self.look.currentData(),
                                 aspect, self.transparent.isChecked(), self.quality.currentData())

    def _emit_build(self):
        if self.go.isEnabled():
            self.build_clicked.emit(self.message())

    def _emit_render(self, video):
        if not self.shot.isEnabled():
            return
        w = self.weapon.currentData()
        pose = Path(self.pose.currentData().replace(studio.ADS, "_ads")).stem.split("_", 3)[-1]
        view = "character" if self.character_mode() else self.camera.currentData()
        name = f"{Path(w['path']).stem.replace('_merged', '')}_{pose}_{view}"
        aspect = studio.ASPECTS[max(0, self.aspect.checkedId())].replace(":", "x")
        out = studio.renders_dir(self.cfg.saluki_export_dir) / f"{name}_{aspect}.{'mp4' if video else 'png'}"
        n = 2
        while out.exists():
            out = out.with_name(f"{name}_{aspect}_{n}{out.suffix}")
            n += 1
        self.render_clicked.emit(self.message(), str(out), video)

    def _series(self):
        if not self.series_btn.isEnabled():
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Render series")
        dl = QVBoxLayout(dlg)
        dl.addWidget(label("Tick the weapons and camos. Each weapon gets a picture with each camo, "
                           "with the pose, camera and light you picked.", "muted", wrap=True))
        lists = QHBoxLayout()
        wl, cl = QListWidget(), QListWidget()
        for i in range(self.weapon.count()):
            it = QListWidgetItem(self.weapon.itemText(i))
            it.setData(Qt.UserRole, self.weapon.itemData(i))
            it.setCheckState(Qt.Checked if i == self.weapon.currentIndex() else Qt.Unchecked)
            wl.addItem(it)
        for i in range(self.camo.count()):
            it = QListWidgetItem(self.camo.itemIcon(i), self.camo.itemText(i))
            it.setData(Qt.UserRole, self.camo.itemData(i))
            it.setCheckState(Qt.Checked if i == self.camo.currentIndex() else Qt.Unchecked)
            cl.addItem(it)
        for caption, lw in (("WEAPONS", wl), ("CAMOS", cl)):
            col = QVBoxLayout()
            col.addWidget(label(caption, "lbl"))
            col.addWidget(lw)
            lists.addLayout(col)
        dl.addLayout(lists, 1)
        video = QCheckBox("Videos instead of pictures")
        dl.addWidget(video)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Render")
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        dl.addWidget(bb)
        dlg.resize(720, 520)
        if dlg.exec() != QDialog.Accepted:
            return
        weapons = [dict(wl.item(i).data(Qt.UserRole), name=Path(wl.item(i).data(Qt.UserRole)["path"]).stem
                        .replace("_merged", "")) for i in range(wl.count()) if wl.item(i).checkState() == Qt.Checked]
        camos = [cl.item(i).data(Qt.UserRole) or "" for i in range(cl.count()) if cl.item(i).checkState() == Qt.Checked]
        if not weapons or not camos:
            self.log.appendPlainText("Tick at least one weapon and one camo.")
            return
        jobs = studio.series(self.message(), weapons, camos,
                             lambda code: studio.weapon_anims(self.cfg.saluki_export_dir, code))
        if not jobs:
            self.log.appendPlainText("None of those weapons has exported animations yet.")
            return
        aspect = studio.ASPECTS[max(0, self.aspect.checkedId())].replace(":", "x")
        folder = studio.renders_dir(self.cfg.saluki_export_dir) / "series"
        ext = "mp4" if video.isChecked() else "png"
        planned = [(m, str(self._free(folder / f"{name}_{aspect}.{ext}"))) for m, name in jobs]
        self.series_clicked.emit(planned, video.isChecked())

    def _compare(self):
        if not self.compare_btn.isEnabled():
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Compare camos")
        dl = QVBoxLayout(dlg)
        dl.addWidget(label("Tick the camos in the order you want them. The video shows the weapon with each one "
                           "for a moment, fading to the next, with the camo's name.", "muted", wrap=True))
        cl = QListWidget()
        for i in range(self.camo.count()):
            if not self.camo.itemData(i):
                continue
            it = QListWidgetItem(self.camo.itemIcon(i), self.camo.itemText(i))
            it.setData(Qt.UserRole, self.camo.itemData(i))
            it.setCheckState(Qt.Checked if i == self.camo.currentIndex() else Qt.Unchecked)
            cl.addItem(it)
        dl.addWidget(cl, 1)
        row = QHBoxLayout()
        row.addWidget(label("Seconds per camo", "muted"))
        secs = QDoubleSpinBox()
        secs.setRange(0.5, 10.0)
        secs.setSingleStep(0.5)
        secs.setValue(1.5)
        row.addWidget(secs)
        row.addStretch(1)
        dl.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Render")
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        dl.addWidget(bb)
        dlg.resize(520, 560)
        if dlg.exec() != QDialog.Accepted:
            return
        picked = [{"camo": cl.item(i).data(Qt.UserRole), "name": cl.item(i).text()}
                  for i in range(cl.count()) if cl.item(i).checkState() == Qt.Checked]
        if len(picked) < 2:
            self.log.appendPlainText("Tick at least two camos.")
            return
        m = self.message()
        m["compare"], m["hold"] = picked, secs.value()
        w = self.weapon.currentData()
        aspect = studio.ASPECTS[max(0, self.aspect.checkedId())].replace(":", "x")
        out = self._free(studio.renders_dir(self.cfg.saluki_export_dir)
                         / f"{Path(w['path']).stem.replace('_merged', '')}_camos_{aspect}.mp4")
        self.render_clicked.emit(m, str(out), True)

    @staticmethod
    def _free(out):
        n, base = 2, out
        while out.exists():
            out = base.with_name(f"{base.stem}_{n}{base.suffix}")
            n += 1
        return out

    def render_done(self, path):
        self.last_out = path
        self.share.setEnabled(True)
        if path.lower().endswith(".png"):
            self.preview.show_file(path)
        self.log.appendPlainText("Saved " + path)

    def _open_folder(self):
        d = studio.renders_dir(self.cfg.saluki_export_dir)
        d.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))
