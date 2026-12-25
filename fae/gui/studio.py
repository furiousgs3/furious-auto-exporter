"""Studio screen: put together a first-person scene (weapon + camo + arms + pose + camera + look)
and send it to Blender or render it straight to a picture or a video."""
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QPixmap, QIcon, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QCheckBox, QLabel,
                               QPlainTextEdit, QScrollArea, QProgressBar, QSizePolicy, QButtonGroup)
from . import theme
from .widgets import label, title, button
from .. import history, studio, camolib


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
        for key, text in studio.LOOKS:
            self.look.addItem(text, key)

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
        self.folder = button("", None, "folder")
        self.folder.setToolTip("Open the renders folder")
        self.go.clicked.connect(lambda: self._emit_build())
        self.shot.clicked.connect(lambda: self._emit_render(False))
        self.video.clicked.connect(lambda: self._emit_render(True))
        self.folder.clicked.connect(self._open_folder)
        btns.addWidget(self.go, 2)
        btns.addWidget(self.shot, 1)
        btns.addWidget(self.video, 1)
        btns.addWidget(self.folder)
        rl.addLayout(btns)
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
        for w in (self.op_caption, self.operator):
            w.setVisible(char)
        self.camera.setEnabled(not char)
        if char and self.aspect.checkedId() == 0:
            self.aspect.button(3).setChecked(True)          # 4:5 suits a standing figure
        self._update_buttons()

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
        for text, path in anims:
            self.pose.addItem(text, path)
        self.pose.setCurrentIndex(max(0, self.pose.findText(cur)))
        if not w:
            self.pose_hint.setText("Export a weapon first (Weapons page); it shows up here.")
        elif not anims:
            self.pose_hint.setText("No animations for this weapon yet. In Saluki search "
                                   f"{studio.anim_search(w['codename'])}, select all and press Export Selected.")
        else:
            self.pose_hint.setText("")
        self.pose_hint.setVisible(bool(self.pose_hint.text()))
        self.copy_search.setVisible(bool(w) and not anims)
        camo = (w or {}).get("camo")
        if camo:
            self.camo.setCurrentIndex(max(0, self.camo.findData(camo)))
        self._update_buttons()

    def _update_buttons(self):
        ok = bool(self.weapon.currentData() and self.arms.currentData() and self.pose.currentData())
        if self.character_mode():
            ok = ok and bool(self.operator.currentData())
        for b in (self.go, self.shot, self.video):
            b.setEnabled(ok and not getattr(self, "_busy", False))
        still = (self.pose.currentData() or "").endswith(studio.ADS) or "idle" in (self.pose.currentData() or "")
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
            QGuiApplication.clipboard().setText(studio.anim_search(w["codename"]))
            self.log.appendPlainText("Copied: " + studio.anim_search(w["codename"]) + "\nIn Saluki paste it in the "
                                     "search box, select all and press Export Selected. The poses show up here "
                                     "by themselves.")
            try:
                from .. import saluki
                saluki.open_saluki(self.cfg.saluki_exe)
            except Exception as e:                      # not on Windows, or Saluki missing
                self.log.appendPlainText(f"Could not open Saluki: {e}")

    def message(self):
        w = self.weapon.currentData()
        aspect = studio.ASPECTS[max(0, self.aspect.checkedId())]
        if self.character_mode():
            op = self.operator.currentData()
            return studio.character_msg(op["body"], op["head"], op.get("arms") or self.arms.currentData(),
                                        w["path"], self.pose.currentData(), self.camo.currentData() or "",
                                        self.look.currentData(), aspect, self.transparent.isChecked(),
                                        self.quality.currentData())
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

    def render_done(self, path):
        self.last_out = path
        if path.lower().endswith(".png"):
            self.preview.show_file(path)
        self.log.appendPlainText("Saved " + path)

    def _open_folder(self):
        d = studio.renders_dir(self.cfg.saluki_export_dir)
        d.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))
