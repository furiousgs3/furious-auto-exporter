"""Draws the Furious Auto Exporter mark as SVG (source of assets/logo)."""
import re, pathlib
P = pathlib.Path(__file__).resolve().parent.parent / 'assets' / 'logo'
SH = "M13 3H51L61 13V35.5L32 61.5L3 35.5V13Z"
FACET = "M32 3H51L61 13V35.5L32 61.5Z"
RIM = "M14.4 6.4H49.6L57.6 14.4V34L32 57L6.4 34V14.4Z"
F = "M20 14H47L43.5 21H28V27.5H40L36.5 34.5H28V53.2L20 46Z"
BOLT = "M51 20H57L52 29H57L45 47L49 34H43Z"

def defs(p):
    return (f'<defs><linearGradient id="{p}b" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="#FFA24D"></stop><stop offset="0.5" stop-color="#FF5A1F"></stop><stop offset="1" stop-color="#C92A06"></stop></linearGradient>'
            f'<linearGradient id="{p}k" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFF1E4" stop-opacity="1"></stop><stop offset="0.4" stop-color="#FFD9B8" stop-opacity="0.3"></stop><stop offset="0.65" stop-color="#FFB27A" stop-opacity="0.12"></stop><stop offset="1" stop-color="#FFD2AE" stop-opacity="0.8"></stop></linearGradient>'
            f'<filter id="{p}g" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="1.1"></feGaussianBlur></filter><clipPath id="{p}c"><path d="{SH}"></path></clipPath>'
            f'<linearGradient id="{p}f" x1="0.2" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#160904" stop-opacity="0.95"></stop><stop offset="0.6" stop-color="#2E1207" stop-opacity="0.9"></stop><stop offset="1" stop-color="#6A2B10" stop-opacity="0.85"></stop></linearGradient>'
            f'<linearGradient id="{p}e" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFE3CC" stop-opacity="0.8"></stop><stop offset="0.5" stop-color="#FFC9A0" stop-opacity="0.2"></stop><stop offset="1" stop-color="#FFC9A0" stop-opacity="0.55"></stop></linearGradient>'
            f'<linearGradient id="{p}d" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2E323A"></stop><stop offset="1" stop-color="#0B0C0F"></stop></linearGradient>'
            f'<linearGradient id="{p}w" x1="0.2" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFB060"></stop><stop offset="1" stop-color="#E8410F"></stop></linearGradient></defs>')

GT = 'translate(1.8 4.5) scale(0.85)'
def mark(p, size, light=False, rim=True, label=None, style=""):
    hair = 1.1 if size >= 40 else 0.8
    rw = 2 * hair * 64 / size
    gw = hair * 64 / size / 0.85
    a = f'role="img" aria-label="{label}"' if label else 'aria-hidden="true"'
    body = f"url(#{p}d)" if light else f"url(#{p}b)"
    ink = f"url(#{p}w)" if light else f"url(#{p}f)"
    s = f'<svg width="{size}" height="{size}" viewBox="0 0 64 64" {a} style="{style}">' + defs(p)
    s += f'<path d="{SH}" fill="{body}"></path>'
    if rim:
        s += (f'<g clip-path="url(#{p}c)"><path d="{SH}" fill="none" stroke="url(#{p}k)" stroke-width="4" stroke-opacity="0.35" filter="url(#{p}g)"></path>'
              f'<path d="{SH}" fill="none" stroke="url(#{p}k)" stroke-width="{rw:.2f}"></path></g>')
    edge = f' stroke="url(#{p}e)" stroke-width="{gw:.2f}" stroke-linejoin="round"' if rim and size >= 40 else ''
    s += f'<g transform="{GT}"><path d="{F}" fill="{ink}"{edge}></path><path d="{BOLT}" fill="{ink}"{edge}></path></g></svg>'
    return s

def flat_glyph(size, color):
    return f'<svg width="{size}" height="{size}" viewBox="0 0 64 64" aria-hidden="true"><path d="{F}" fill="{color}"></path><path d="{BOLT}" fill="{color}"></path></svg>'

def mono(size):
    return f'<svg width="{size}" height="{size}" viewBox="0 0 64 64" aria-hidden="true"><path d="{SH}" fill="#F5F5F4"></path><g transform="translate(1.8 4.5) scale(0.85)"><path d="{F}" fill="#16181D"></path><path d="{BOLT}" fill="#16181D"></path></g></svg>'

svg_re = re.compile(r'<svg width="(\d+)" height="\1" viewBox="0 0 64 64"[^>]*>.*?</svg>', re.S)
