"""Crisp UI glyphs (nav icons, metric icons, buttons) drawn with Pillow."""
from __future__ import annotations

import math
from functools import lru_cache

import customtkinter as ctk
from PIL import Image, ImageDraw

from utils.colors import hex_to_rgb

W = 5  # default stroke width on the 64-unit grid


class _Pen:
    """Draws on a 64x64 design grid, scaled to the super-sampled canvas."""

    def __init__(self, d: ImageDraw.ImageDraw, k: float, col):
        self.d, self.k, self.col = d, k, col

    def p(self, x, y):
        return (x * self.k, y * self.k)

    def box(self, x0, y0, x1, y1):
        return (x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k)

    def line(self, pts, w=W):
        k = self.k
        pts = [(x * k, y * k) for x, y in pts]
        self.d.line(pts, fill=self.col, width=int(w * k), joint="curve")
        r = w * k / 2
        for x, y in (pts[0], pts[-1]):
            self.d.ellipse((x - r, y - r, x + r, y + r), fill=self.col)

    def ring(self, x0, y0, x1, y1, w=W):
        self.d.ellipse(self.box(x0, y0, x1, y1), outline=self.col, width=int(w * self.k))

    def disc(self, cx, cy, r):
        self.d.ellipse(self.box(cx - r, cy - r, cx + r, cy + r), fill=self.col)

    def arc(self, bbox, a0, a1, w=W):
        self.d.arc(self.box(*bbox), a0, a1, fill=self.col, width=int(w * self.k))

    def poly(self, pts):
        self.d.polygon([(x * self.k, y * self.k) for x, y in pts], fill=self.col)

    def rrect(self, bbox, r, fill=True, w=W):
        if fill:
            self.d.rounded_rectangle(self.box(*bbox), radius=r * self.k, fill=self.col)
        else:
            self.d.rounded_rectangle(self.box(*bbox), radius=r * self.k, outline=self.col, width=int(w * self.k))


def _star_pts(cx, cy, ro, ri):
    pts = []
    for i in range(10):
        a = math.radians(i * 36 - 90)
        r = ro if i % 2 == 0 else ri
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def _g_home(p):
    p.line([(9, 31), (32, 11), (55, 31)]); p.line([(16, 27), (16, 52), (48, 52), (48, 27)])
    p.line([(27, 52), (27, 38), (37, 38), (37, 52)])


def _g_star(p):
    p.line(_star_pts(32, 33, 24, 10.5) + [_star_pts(32, 33, 24, 10.5)[0]], 4)


def _g_star_fill(p):
    p.poly(_star_pts(32, 33, 25, 11))
    p.line(_star_pts(32, 33, 24, 11) + [_star_pts(32, 33, 24, 11)[0]], 4)


def _g_clock(p):
    p.ring(8, 8, 56, 56); p.line([(32, 19), (32, 32), (42, 38)])


def _g_chart(p):
    p.rrect((11, 34, 22, 53), 3); p.rrect((26.5, 19, 37.5, 53), 3); p.rrect((42, 27, 53, 53), 3)


def _g_gear(p):
    p.disc(32, 32, 17)
    for i in range(8):
        a = math.radians(i * 45)
        p.line([(32 + math.cos(a) * 15, 32 + math.sin(a) * 15), (32 + math.cos(a) * 25, 32 + math.sin(a) * 25)], 9.5)
    p.d.ellipse(p.box(25, 25, 39, 39), fill=(0, 0, 0, 0))


def _g_drop(p):
    p.poly([(32, 5), (17.5, 33), (46.5, 33)]); p.disc(32, 39, 15.5)


def _g_thermo(p):
    p.rrect((26, 7, 38, 41), 6, fill=False, w=4.5); p.disc(32, 46, 11); p.line([(32, 24), (32, 44)], 5)


def _g_gauge(p):
    p.arc((8, 12, 56, 60), 180, 360, 5); p.line([(32, 38), (43, 24)], 5); p.disc(32, 38, 5)
    p.line([(10, 36), (14, 36)], 4); p.line([(50, 36), (54, 36)], 4)


def _g_eye(p):
    p.d.ellipse(p.box(7, 18, 57, 46), outline=p.col, width=int(4.5 * p.k)); p.disc(32, 32, 9)


def _g_sun(p):
    p.ring(21, 21, 43, 43, 5)
    for i in range(8):
        a = math.radians(i * 45)
        p.line([(32 + math.cos(a) * 17, 32 + math.sin(a) * 17), (32 + math.cos(a) * 25, 32 + math.sin(a) * 25)], 5)


def _g_cloud(p):
    u = 50
    for (cx, cy, r) in ((-0.22, 0.02, 0.17), (-0.02, -0.10, 0.25), (0.2, 0, 0.19)):
        p.disc(32 + cx * u, 34 + cy * u, r * u)
    p.rrect((32 - 0.4 * u, 34, 32 + 0.4 * u, 34 + 0.2 * u), 0.1 * u)


def _g_umbrella(p):
    p.d.pieslice(p.box(7, 9, 57, 49), 180, 360, fill=p.col); p.line([(32, 30), (32, 52), (26, 56)], 4.5)


def _g_wind(p):
    p.line([(7, 28), (36, 28)], 5); p.arc((28, 12, 46, 28), 270, 90, 5)
    p.line([(7, 40), (44, 40)], 5); p.line([(15, 52), (34, 52)], 5)


def _g_search(p):
    p.ring(9, 9, 43, 43, 5.5); p.line([(39, 39), (54, 54)], 6)


def _g_pin(p):
    p.disc(32, 24, 17); p.poly([(18, 33), (46, 33), (32, 58)])
    p.d.ellipse(p.box(25.5, 17.5, 38.5, 30.5), fill=(0, 0, 0, 0))


def _g_refresh(p):
    p.arc((11, 11, 53, 53), 40, 330, 5.5); p.poly([(50, 5), (56, 24), (36, 21)])


def _g_download(p):
    p.line([(32, 8), (32, 40)], 5); p.line([(19, 28), (32, 41), (45, 28)], 5); p.line([(11, 54), (53, 54)], 5)


def _g_trash(p):
    p.line([(10, 17), (54, 17)], 5); p.line([(25, 17), (25, 9), (39, 9), (39, 17)], 4.5)
    p.line([(16, 17), (19, 54), (45, 54), (48, 17)], 5); p.line([(27, 27), (27, 45)], 4); p.line([(37, 27), (37, 45)], 4)


def _g_menu(p):
    for y in (16, 32, 48):
        p.line([(10, y), (54, y)], 5.5)


def _g_moon(p):
    p.disc(32, 32, 23)
    p.d.ellipse(p.box(32 - 4, 32 - 24, 32 + 36, 32 + 16), fill=(0, 0, 0, 0))


def _g_warn(p):
    p.line([(32, 8), (6, 54), (58, 54), (32, 8)], 5); p.line([(32, 25), (32, 38)], 5); p.disc(32, 46, 3)


def _g_plus(p):
    p.line([(32, 12), (32, 52)], 6); p.line([(12, 32), (52, 32)], 6)


def _g_x(p):
    p.line([(16, 16), (48, 48)], 6); p.line([(48, 16), (16, 48)], 6)


def _g_locate(p):
    p.ring(15, 15, 49, 49, 5); p.disc(32, 32, 6)
    for a in (0, 90, 180, 270):
        r = math.radians(a)
        p.line([(32 + math.cos(r) * 22, 32 + math.sin(r) * 22), (32 + math.cos(r) * 29, 32 + math.sin(r) * 29)], 5)


def _g_check(p):
    p.line([(13, 34), (27, 47), (51, 18)], 7)


def _g_leaf(p):
    p.line([(10, 54), (48, 14)], 4)
    p.poly([(14, 40), (22, 18), (46, 10), (54, 12), (52, 36), (30, 52)])


def _g_palette(p):
    p.ring(8, 8, 56, 56, 5); p.disc(24, 26, 4); p.disc(38, 22, 4); p.disc(44, 34, 4)


def _g_bell(p):
    p.line([(14, 46), (50, 46)], 5); p.arc((16, 10, 48, 46), 180, 360, 5)
    p.line([(16, 28), (16, 46)], 5); p.line([(48, 28), (48, 46)], 5); p.disc(32, 54, 4)


def _g_info(p):
    p.ring(8, 8, 56, 56, 5); p.line([(32, 28), (32, 44)], 5.5); p.disc(32, 19, 3.2)


def _g_sunrise(p):
    p.line([(8, 46), (56, 46)], 5); p.arc((20, 22, 44, 46), 180, 360, 5)
    p.line([(32, 10), (32, 17)], 5); p.line([(12, 30), (17, 34)], 5); p.line([(52, 30), (47, 34)], 5)


_GLYPHS = {
    "home": _g_home, "star": _g_star, "star_fill": _g_star_fill, "clock": _g_clock, "chart": _g_chart,
    "gear": _g_gear, "drop": _g_drop, "thermo": _g_thermo, "gauge": _g_gauge, "eye": _g_eye, "sun": _g_sun,
    "cloud": _g_cloud, "umbrella": _g_umbrella, "wind": _g_wind, "search": _g_search, "pin": _g_pin,
    "refresh": _g_refresh, "download": _g_download, "trash": _g_trash, "menu": _g_menu, "moon": _g_moon,
    "warn": _g_warn, "plus": _g_plus, "x": _g_x, "locate": _g_locate, "check": _g_check, "leaf": _g_leaf,
    "palette": _g_palette, "bell": _g_bell, "info": _g_info, "sunrise": _g_sunrise,
}


@lru_cache(maxsize=512)
def glyph_image(name: str, px: int, color: str, ss: int = 4) -> Image.Image:
    S = px * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rgb = hex_to_rgb(color)
    _GLYPHS[name](_Pen(d, S / 64.0, (*rgb, 255)))
    return img.resize((px, px), Image.LANCZOS)


@lru_cache(maxsize=512)
def glyph(name: str, size: int, color: str) -> ctk.CTkImage:
    """CTkImage of a glyph, rendered at 2x for sharpness on HiDPI screens."""
    img = glyph_image(name, size * 2, color)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
