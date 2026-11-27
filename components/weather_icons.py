"""Anti-aliased weather icons drawn with Pillow (super-sampled), optionally animated."""
from __future__ import annotations

import math
from functools import lru_cache

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter

from utils.colors import blend, hex_to_rgb

SUN = (255, 200, 61)
SUN_HI = (255, 226, 132)
SUN_RAY = (255, 176, 32)
MOON = (250, 224, 138)
MOON_SHADE = (222, 214, 180)
RAIN = (90, 170, 255)
BOLT = (255, 208, 52)


def _circle(cx, cy, r):
    return (cx - r, cy - r, cx + r, cy + r)


def _round_line(d, p0, p1, width, fill):
    d.line([p0, p1], fill=fill, width=max(1, int(width)))
    r = width / 2
    d.ellipse(_circle(p0[0], p0[1], r), fill=fill)
    d.ellipse(_circle(p1[0], p1[1], r), fill=fill)


def _glow(img, cx, cy, r, color, alpha):
    # seed the layer with the glow colour so the blur doesn't mix in black from transparent pixels
    layer = Image.new("RGBA", img.size, (*color, 0))
    ImageDraw.Draw(layer).ellipse(_circle(cx, cy, r), fill=(*color, alpha))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(r * 0.28)))


def _draw_sun(img, d, cx, cy, r, phase):
    _glow(img, cx, cy, r * 1.45, SUN, 95)
    for i in range(8):
        a = math.radians(i * 45 + phase * 22)
        p0 = (cx + math.cos(a) * r * 1.45, cy + math.sin(a) * r * 1.45)
        p1 = (cx + math.cos(a) * r * 1.88, cy + math.sin(a) * r * 1.88)
        _round_line(d, p0, p1, r * 0.3, SUN_RAY)
    d.ellipse(_circle(cx, cy, r), fill=SUN)
    d.ellipse(_circle(cx - r * 0.18, cy - r * 0.2, r * 0.62), fill=SUN_HI)
    d.ellipse(_circle(cx + r * 0.05, cy + r * 0.05, r * 0.86), fill=SUN)  # keep the rim crisp
    d.ellipse(_circle(cx - r * 0.2, cy - r * 0.22, r * 0.45), fill=(255, 214, 96))


def _draw_moon(img, d, cx, cy, r, phase):
    _glow(img, cx, cy, r * 1.35, (210, 220, 255), 60)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse(_circle(cx, cy, r), fill=MOON)
    ld.ellipse(_circle(cx + r * 0.52, cy - r * 0.34, r * 0.86), fill=(0, 0, 0, 0))
    img.alpha_composite(layer)
    # twinkling stars
    tw = 0.6 + 0.4 * math.sin(phase * 2.2)
    for (sx, sy, sr) in ((0.95, -0.95, 0.13), (1.35, -0.2, 0.09), (0.55, -1.45, 0.08)):
        _star(d, cx + sx * r, cy + sy * r, r * sr * (0.8 + 0.4 * tw), (255, 255, 255))


def _star(d, cx, cy, r, fill):
    pts = []
    for i in range(8):
        ang = math.radians(i * 45 - 90)
        rr = r if i % 2 == 0 else r * 0.38
        pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
    d.polygon(pts, fill=fill)


def _cloud_shape(d, cx, cy, u, fill):
    d.ellipse(_circle(cx - 0.22 * u, cy + 0.02 * u, 0.16 * u), fill=fill)
    d.ellipse(_circle(cx - 0.02 * u, cy - 0.10 * u, 0.24 * u), fill=fill)
    d.ellipse(_circle(cx + 0.20 * u, cy, 0.18 * u), fill=fill)
    d.rounded_rectangle((cx - 0.38 * u, cy, cx + 0.38 * u, cy + 0.18 * u), radius=0.09 * u, fill=fill)


def _draw_cloud(d, cx, cy, u, col, shade):
    _cloud_shape(d, cx, cy + 0.03 * u, u, shade)
    _cloud_shape(d, cx, cy, u, col)


def _layer_lines(img, items):
    """Draw round-capped, alpha-faded strokes onto a transparent layer and composite."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for p0, p1, w, rgba in items:
        _round_line(ld, p0, p1, w, rgba)
    img.alpha_composite(layer)


def _fade(t):
    return max(0.0, min(1.0, min(t * 5, (1 - t) * 2.4)))


# ---------------------------------------------------------------------------
# per-kind renderers: (img, draw, S, phase, cloud_rgb, shade_rgb)
# ---------------------------------------------------------------------------
def _k_sun(img, d, S, phase, cl, sh):
    _draw_sun(img, d, S * 0.5, S * 0.5, S * 0.19, phase)


def _k_moon(img, d, S, phase, cl, sh):
    _draw_moon(img, d, S * 0.46, S * 0.54, S * 0.26, phase)


def _k_partly_day(img, d, S, phase, cl, sh):
    _draw_sun(img, d, S * 0.64, S * 0.35, S * 0.14, phase)
    _draw_cloud(d, S * 0.46 + math.sin(phase) * S * 0.01, S * 0.55, S * 0.74, cl, sh)


def _k_partly_night(img, d, S, phase, cl, sh):
    _draw_moon(img, d, S * 0.62, S * 0.36, S * 0.2, phase)
    _draw_cloud(d, S * 0.46 + math.sin(phase) * S * 0.01, S * 0.56, S * 0.74, cl, sh)


def _k_cloud(img, d, S, phase, cl, sh):
    dx = math.sin(phase) * S * 0.012
    _draw_cloud(d, S * 0.64 - dx, S * 0.36, S * 0.5, sh, blend_rgb(sh, (0, 0, 0), 0.18))
    _draw_cloud(d, S * 0.45 + dx, S * 0.56, S * 0.76, cl, sh)


def _k_fog(img, d, S, phase, cl, sh):
    _draw_cloud(d, S * 0.5, S * 0.36, S * 0.68, cl, sh)
    for i, (y, wd) in enumerate(((0.66, 0.56), (0.77, 0.42), (0.88, 0.5))):
        off = math.sin(phase * 0.9 + i * 1.7) * S * 0.04
        x0 = S * 0.5 - S * wd / 2 + off
        _round_line(d, (x0, S * y), (x0 + S * wd, S * y), S * 0.05, cl)


def _rain_cloud(img, d, S, phase, cl, sh, dark=0.0):
    c, s = cl, sh
    if dark:
        c, s = blend_rgb(cl, (40, 50, 80), dark), blend_rgb(sh, (30, 38, 62), dark)
    _draw_cloud(d, S * 0.5, S * 0.34, S * 0.74, c, s)


def _k_rain(img, d, S, phase, cl, sh):
    _rain_cloud(img, d, S, phase, cl, sh, 0.12)
    items = []
    for i in range(4):
        t = (phase * 0.45 + i / 4) % 1
        x = S * (0.31 + i * 0.125) - t * S * 0.05
        y = S * 0.58 + t * S * 0.3
        a = int(255 * _fade(t))
        items.append(((x, y), (x - S * 0.035, y + S * 0.09), S * 0.04, (*RAIN, a)))
    _layer_lines(img, items)


def _k_snow(img, d, S, phase, cl, sh):
    _rain_cloud(img, d, S, phase, cl, sh)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for i in range(5):
        t = (phase * 0.22 + i / 5) % 1
        x = S * (0.27 + i * 0.115) + math.sin((t * 6) + i) * S * 0.02
        y = S * 0.6 + t * S * 0.32
        a = int(255 * _fade(t))
        r = S * 0.034
        ld.ellipse(_circle(x, y, r), fill=(236, 246, 255, a), outline=(140, 190, 240, a), width=max(1, int(S * 0.008)))
    img.alpha_composite(layer)


def _k_thunder(img, d, S, phase, cl, sh):
    _rain_cloud(img, d, S, phase, cl, sh, 0.35)
    flash = max(0.0, math.sin(phase * 2.6)) ** 6
    if flash > 0.05:
        _glow(img, S * 0.52, S * 0.72, S * 0.2, BOLT, int(120 * flash))
    pts = [(0.53, 0.52), (0.40, 0.74), (0.505, 0.74), (0.44, 0.95), (0.66, 0.67), (0.55, 0.67), (0.62, 0.52)]
    d.polygon([(x * S, y * S) for x, y in pts], fill=BOLT)


_KINDS = {
    "sun": _k_sun, "moon": _k_moon, "partly_day": _k_partly_day, "partly_night": _k_partly_night,
    "cloud": _k_cloud, "fog": _k_fog, "rain": _k_rain, "snow": _k_snow, "thunder": _k_thunder,
}


def blend_rgb(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def render_icon(kind: str, size: int, phase: float = 0.0, cloud: str = "#FFFFFF",
                shade: str = "#D3DEEC", ss: int = 3) -> Image.Image:
    """Return an RGBA image of the weather icon."""
    S = int(size * ss)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _KINDS.get(kind, _k_cloud)(img, d, S, phase, hex_to_rgb(cloud), hex_to_rgb(shade))
    return img.resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=256)
def _cached(kind, px, cloud, shade):
    return render_icon(kind, px, 0.0, cloud, shade, ss=3)


def ctk_icon(kind: str, size: int, colors: dict) -> ctk.CTkImage:
    """Static icon sized for UI cards (rendered at 2x for HiDPI crispness)."""
    img = _cached(kind, size * 2, colors["cloud"], colors["cloud_shade"])
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
