"""Puts a transparent render over a background picture (a map screenshot, a wallpaper...)."""
from pathlib import Path

IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def backgrounds_dir(export_dir):
    return Path(export_dir or ".") / "backgrounds"


def list_backgrounds(export_dir):
    d = backgrounds_dir(export_dir)
    return sorted(p for p in d.iterdir() if p.suffix.lower() in IMAGE_TYPES) if d.is_dir() else []


def over_background(render_path, background_path, out_path=None, dim=0.0, blur=0):
    """Draws the render over the background, which is scaled to cover the frame and centered.
    dim (0..1) darkens the background so the weapon pops; blur softens it (pixels). Returns out_path."""
    from PySide6.QtCore import Qt, QRectF
    from PySide6.QtGui import QImage, QPainter, QColor
    fg = QImage(str(render_path))
    bg = QImage(str(background_path))
    if fg.isNull() or bg.isNull():
        raise RuntimeError("Could not read the render or the background picture")
    w, h = fg.width(), fg.height()
    scale = max(w / bg.width(), h / bg.height())
    sw, sh = bg.width() * scale, bg.height() * scale
    if blur:
        small = bg.scaled(max(1, int(bg.width() / (blur + 1))), max(1, int(bg.height() / (blur + 1))),
                          Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        bg = small.scaled(bg.width(), bg.height(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    out = QImage(w, h, QImage.Format_RGB32)
    p = QPainter(out)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage(QRectF((w - sw) / 2, (h - sh) / 2, sw, sh), bg)
    if dim > 0:
        p.fillRect(0, 0, w, h, QColor(0, 0, 0, int(255 * min(1.0, dim))))
    p.drawImage(0, 0, fg)
    p.end()
    out_path = str(out_path or Path(render_path).with_name(Path(render_path).stem + "_bg.png"))
    if not out.save(out_path):
        raise RuntimeError("Could not save " + out_path)
    return out_path
