"""Pillow-rendered graphics: gradients, scale bars, wind compass, sun arc, app logo."""
from __future__ import annotations

import math
from datetime import datetime
from typing import Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from utils.colors import blend, hex_to_rgb


def _font(px: int):
    try:
        return ImageFont.load_default(size=px)      # Pillow >= 10.1
    except TypeError:                                # pragma: no cover - very old Pillow
        return ImageFont.load_default()


# ---------------------------------------------------------------------------
def round_corners(img: Image.Image, radius: int, bg: str) -> Image.Image:
    """Return an RGB copy of `img` whose corners are filled with the `bg` colour."""
    w, h = img.size
    ss = 3
    mask = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=radius * ss, fill=255)
    mask = mask.resize((w, h), Image.LANCZOS)
    base = Image.new("RGB", (w, h), bg)
    base.paste(img.convert("RGB"), (0, 0), mask)
    return base


def gradient_image(w: int, h: int, c1: str, c2: str, radius: int = 0, bg: Optional[str] = None,
                   weights: Tuple[float, float] = (0.45, 0.55)) -> Image.Image:
    """Diagonal gradient (top-left c1 -> bottom-right c2) with optionally rounded corners."""
    w, h = max(2, int(w)), max(2, int(h))
    xs = np.linspace(0, 1, w)[None, :]
    ys = np.linspace(0, 1, h)[:, None]
    t = (xs * weights[0] + ys * weights[1])[..., None]
    a, b = np.array(hex_to_rgb(c1), float), np.array(hex_to_rgb(c2), float)
    img = Image.fromarray((a + (b - a) * t).astype("uint8"), "RGB")
    if radius:
        return round_corners(img, radius, bg or "#000000")
    return img


def soft_glow(w: int, h: int, cx: float, cy: float, r: float, color=(255, 255, 255), alpha=60) -> Image.Image:
    layer = Image.new("RGBA", (w, h), (*color, 0))
    ImageDraw.Draw(layer).ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*color, alpha))
    return layer.filter(ImageFilter.GaussianBlur(r * 0.45))


# ---------------------------------------------------------------------------
def scale_bar_image(width: int, height: int, value: float, vmax: float,
                    segments: Sequence[Tuple[float, str]], marker_ring: str = "#FFFFFF") -> Image.Image:
    """Segmented colour bar with a circular marker at `value` (rendered 2x)."""
    k = 2
    W, H = width * k, height * k
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bar_h = int(H * 0.42)
    y0 = (H - bar_h) // 2
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    prev = 0.0
    for upto, col in segments:
        x0 = int(W * prev / vmax)
        x1 = int(W * min(upto, vmax) / vmax)
        ld.rectangle((x0, y0, x1, y0 + bar_h), fill=col)
        prev = upto
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, y0, W - 1, y0 + bar_h), radius=bar_h // 2, fill=255)
    img.paste(layer, (0, 0), mask)
    d = ImageDraw.Draw(img)
    r = H * 0.46
    x = max(r, min(W - r, W * min(value, vmax) / vmax))
    cy = H / 2
    d.ellipse((x - r, cy - r, x + r, cy + r), fill=marker_ring)
    d.ellipse((x - r * 0.55, cy - r * 0.55, x + r * 0.55, cy + r * 0.55), fill="#1B2A44")
    return img.resize((width, height), Image.LANCZOS)


def compass_image(size: int, degrees: float, colors: dict, accent: str) -> Image.Image:
    """Wind compass. `degrees` is the direction the wind blows FROM; the arrow points where it blows TO."""
    ss = 3
    S = size * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = S / 2
    ring = hex_to_rgb(colors["border"])
    muted = hex_to_rgb(colors["text_muted"])
    d.ellipse((S * 0.04, S * 0.04, S * 0.96, S * 0.96), fill=hex_to_rgb(colors["surface_alt"]),
              outline=ring, width=int(S * 0.012))
    for i in range(36):
        a = math.radians(i * 10)
        major = i % 9 == 0
        r0, r1 = S * (0.405 if major else 0.425), S * 0.455
        d.line([(c + math.sin(a) * r0, c - math.cos(a) * r0), (c + math.sin(a) * r1, c - math.cos(a) * r1)],
               fill=muted if major else ring, width=int(S * (0.016 if major else 0.01)))
    f = _font(int(S * 0.095))
    for label, ang in (("N", 0), ("E", 90), ("S", 180), ("W", 270)):
        a = math.radians(ang)
        col = hex_to_rgb(accent) if label == "N" else muted
        d.text((c + math.sin(a) * S * 0.31, c - math.cos(a) * S * 0.31), label, font=f, fill=col, anchor="mm")
    to = math.radians((degrees + 180) % 360)
    ux, uy = math.sin(to), -math.cos(to)
    px, py = -uy, ux
    tip = (c + ux * S * 0.235, c + uy * S * 0.235)
    tail = (c - ux * S * 0.17, c - uy * S * 0.17)
    wing = S * 0.062
    acc = hex_to_rgb(accent)
    d.polygon([tip, (c + px * wing, c + py * wing), tail, (c - px * wing, c - py * wing)], fill=acc)
    d.polygon([tip, (c + px * wing, c + py * wing), (c, c)], fill=tuple(min(255, int(v * 1.2) + 18) for v in acc))
    d.ellipse((c - S * 0.03, c - S * 0.03, c + S * 0.03, c + S * 0.03), fill=hex_to_rgb(colors["surface"]))
    return img.resize((size, size), Image.LANCZOS)


def sun_arc_image(width: int, height: int, sunrise: Optional[datetime], sunset: Optional[datetime],
                  now: datetime, colors: dict) -> Tuple[Image.Image, bool]:
    """Day arc with the sun placed by time of day. Returns (image, is_daytime)."""
    ss = 3
    W, H = width * ss, height * ss
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, base = W / 2, H * 0.84
    r = min(W * 0.40, H * 0.74)
    bbox = (cx - r, base - r, cx + r, base + r)
    track = hex_to_rgb(colors["border"])
    lw = int(H * 0.028)

    prog, day = 0.0, False
    if sunrise and sunset and sunset > sunrise:
        prog = (now - sunrise) / (sunset - sunrise)
        day = 0 <= prog <= 1
        prog = max(0.0, min(1.0, prog))

    d.line([(cx - r - W * 0.07, base), (cx + r + W * 0.07, base)], fill=track, width=lw)
    for a in range(180, 360, 8):                                   # dashed track
        d.arc(bbox, a, a + 4.5, fill=hex_to_rgb(colors["text_muted"]) + (150,), width=lw)
    sun_col = (245, 176, 39)
    if prog > 0:
        steps = max(2, int(prog * 60))
        for i in range(steps):
            a0 = 180 + 180 * prog * i / steps
            a1 = 180 + 180 * prog * (i + 1) / steps + 0.6
            t = i / steps
            col = tuple(int(v) for v in (np.array((255, 205, 90)) * (1 - t) + np.array(sun_col) * t))
            d.arc(bbox, a0, a1, fill=col, width=int(lw * 1.9))
    ang = math.radians(180 + 180 * prog)
    sx, sy = cx + r * math.cos(ang), base + r * math.sin(ang)
    if day:
        glow = Image.new("RGBA", (W, H), (255, 200, 70, 0))
        ImageDraw.Draw(glow).ellipse((sx - H * 0.16, sy - H * 0.16, sx + H * 0.16, sy + H * 0.16), fill=(255, 200, 70, 130))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(H * 0.05)))
        d = ImageDraw.Draw(img)
        d.ellipse((sx - H * 0.085, sy - H * 0.085, sx + H * 0.085, sy + H * 0.085), fill=(255, 200, 61))
        d.ellipse((sx - H * 0.05, sy - H * 0.06, sx + H * 0.03, sy + H * 0.02), fill=(255, 226, 132))
    else:
        ex = cx + r if prog >= 1 else cx - r
        d.ellipse((ex - H * 0.05, base - H * 0.05, ex + H * 0.05, base + H * 0.05), fill=hex_to_rgb(colors["text_muted"]))
    return img.resize((width, height), Image.LANCZOS), day


def logo_image(size: int, accent: str = "#2F6BFF", accent2: str = "#22C3F4") -> Image.Image:
    """Rounded-square gradient app logo with a sun peeking from behind a cloud."""
    from components.weather_icons import render_icon

    ss = 4
    S = size * ss
    grad = gradient_image(S, S, accent, accent2, weights=(0.3, 0.7))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.26), fill=255)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    icon = render_icon("partly_day", int(S * 0.8), 0.0, cloud="#FFFFFF", shade="#CFE0F7", ss=2)
    out.alpha_composite(icon, (int(S * 0.1), int(S * 0.11)))
    return out.resize((size, size), Image.LANCZOS)
