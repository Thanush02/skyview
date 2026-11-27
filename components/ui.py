"""Shared UI helpers: fonts, DPI scaling, cards, buttons, tooltips, toasts."""
from __future__ import annotations

import tkinter as tk
from functools import lru_cache
from typing import Callable, Optional

import customtkinter as ctk

from components.glyphs import glyph
from config import settings as S

SCALE = 1.0   # set once at start-up from the window's DPI scaling (used for raw Tk canvases)


def set_scale(value: float) -> None:
    global SCALE
    SCALE = float(value or 1.0)


def sc(n: float) -> int:
    """Scale a pixel length for raw Tk widgets (CustomTkinter widgets scale themselves)."""
    return int(round(n * SCALE))


@lru_cache(maxsize=64)
def font(size: int, weight: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(family=S.FONT_FAMILY, size=size, weight=weight)


def tk_font(size: int, weight: str = "normal") -> tuple:
    """Font tuple for raw Tk canvases: negative size = pixels, so it matches `sc()`."""
    return (S.FONT_FAMILY, -sc(size), weight)


class Card(ctk.CTkFrame):
    def __init__(self, parent, colors: dict, radius: int = 18, **kw):
        kw.setdefault("fg_color", colors["surface"])
        kw.setdefault("border_color", colors["border"])
        kw.setdefault("border_width", 1)
        super().__init__(parent, corner_radius=radius, **kw)
        self.colors = colors


def bind_click(widget, callback: Callable, hover: Optional[Callable] = None, leave: Optional[Callable] = None) -> None:
    """Bind a click (and optional hover) handler to a widget and all of its children."""
    widget.bind("<Button-1>", lambda _e: callback(), add="+")
    if hover:
        widget.bind("<Enter>", lambda _e: hover(), add="+")
    if leave:
        widget.bind("<Leave>", lambda _e: leave(), add="+")
    try:
        widget.configure(cursor="hand2")
    except Exception:  # noqa: BLE001
        pass
    for child in widget.winfo_children():
        bind_click(child, callback, hover, leave)


def section_title(parent, colors: dict, title: str, subtitle: str = "") -> ctk.CTkFrame:
    f = ctk.CTkFrame(parent, fg_color="transparent")
    ctk.CTkLabel(f, text=title, font=font(20, "bold"), text_color=colors["text"]).pack(side="left")
    if subtitle:
        ctk.CTkLabel(f, text=subtitle, font=font(13), text_color=colors["text_muted"]).pack(side="left", padx=(10, 0), pady=(4, 0))
    return f


def segmented(parent, c: dict, values, command=None, height: int = 38, size: int = 13) -> ctk.CTkSegmentedButton:
    """Segmented control with readable contrast in both themes (white pill on light, accent on dark)."""
    dark = c["mode"] == "dark"
    sel = c["accent"] if dark else c["surface"]
    return ctk.CTkSegmentedButton(
        parent, values=list(values), command=command, fg_color=c["surface_alt"], selected_color=sel,
        selected_hover_color=c["accent_hover"] if dark else c["surface"], unselected_color=c["surface_alt"],
        unselected_hover_color=c["border"], text_color=c["text"], font=font(size, "bold"), height=height,
        corner_radius=12)


class Tooltip:
    def __init__(self, widget, text: str, delay: int = 450):
        self.widget, self.text, self.delay = widget, text, delay
        self._tip: Optional[tk.Toplevel] = None
        self._job = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _e=None):
        self._cancel()
        self._job = self.widget.after(self.delay, self._show)

    def _cancel(self):
        if self._job:
            try:
                self.widget.after_cancel(self._job)
            except Exception:  # noqa: BLE001
                pass
            self._job = None

    def _show(self):
        if self._tip or not self.widget.winfo_exists():
            return
        x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 8
        self._tip = tk.Toplevel(self.widget)
        self._tip.wm_overrideredirect(True)
        try:
            self._tip.attributes("-topmost", True)
        except tk.TclError:
            pass
        tk.Label(self._tip, text=self.text, bg="#1B2438", fg="#EAF0FB", padx=9, pady=4,
                 font=(S.FONT_FAMILY, -sc(12))).pack()
        self._tip.update_idletasks()
        self._tip.wm_geometry(f"+{x - self._tip.winfo_width() // 2}+{y}")

    def _hide(self, _e=None):
        self._cancel()
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:  # noqa: BLE001
                pass
            self._tip = None


class IconButton(ctk.CTkButton):
    """Square button showing a glyph; supports a tooltip and glyph swapping."""

    def __init__(self, parent, colors: dict, name: str, command: Optional[Callable] = None, size: int = 20,
                 box: int = 44, tooltip: str = "", color: Optional[str] = None, bg: Optional[str] = None,
                 border: bool = True, **kw):
        self._colors, self._size = colors, size
        self._color = color or colors["glyph"]
        super().__init__(
            parent, text="", image=glyph(name, size, self._color), width=box, height=box, corner_radius=14,
            fg_color=bg or colors["surface"], hover_color=colors["accent_soft"],
            border_width=1 if border else 0, border_color=colors["border"], command=command, **kw)
        if tooltip:
            Tooltip(self, tooltip)

    def set_glyph(self, name: str, color: Optional[str] = None) -> None:
        self._color = color or self._color
        self.configure(image=glyph(name, self._size, self._color))


class Toast:
    """Small transient message in the bottom-right corner of the window."""

    def __init__(self, root, colors: dict):
        self._root, self._colors = root, colors
        self._frame: Optional[ctk.CTkFrame] = None
        self._job = None

    def show(self, message: str, kind: str = "info", ms: int = 2800) -> None:
        self.dismiss()
        c = self._colors
        accent = {"info": c["accent"], "success": c["success"], "warning": c["warning"], "error": c["danger"]}.get(kind, c["accent"])
        icon = {"info": "info", "success": "check", "warning": "warn", "error": "warn"}.get(kind, "info")
        f = ctk.CTkFrame(self._root, fg_color=c["surface"], corner_radius=14, border_width=1, border_color=accent)
        ctk.CTkLabel(f, text="", image=glyph(icon, 18, accent)).pack(side="left", padx=(14, 8), pady=12)
        ctk.CTkLabel(f, text=message, font=font(13, "bold"), text_color=c["text"], wraplength=380,
                     justify="left").pack(side="left", padx=(0, 16), pady=12)
        f.place(relx=1.0, rely=1.0, x=-24, y=-24, anchor="se")
        f.lift()
        self._frame = f
        self._job = self._root.after(ms, self.dismiss)

    def dismiss(self) -> None:
        if self._job:
            try:
                self._root.after_cancel(self._job)
            except Exception:  # noqa: BLE001
                pass
            self._job = None
        if self._frame is not None:
            try:
                self._frame.destroy()
            except Exception:  # noqa: BLE001
                pass
            self._frame = None
