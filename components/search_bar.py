"""Search box with debounced autocomplete, keyboard navigation and a 'use my location' button."""
from __future__ import annotations

from typing import Callable, List, Optional

import customtkinter as ctk

from components.glyphs import glyph
from components.ui import IconButton, font
from config import settings as S
from models.weather import Location


class SearchBar(ctk.CTkFrame):
    def __init__(self, parent, colors: dict, runner, suggest_fn: Callable[[str], List[Location]],
                 on_submit: Callable[[str], None], on_select: Callable[[Location], None],
                 on_locate: Optional[Callable[[], None]] = None):
        super().__init__(parent, fg_color=colors["surface"], corner_radius=16, border_width=1,
                         border_color=colors["border"])
        self._c, self._runner, self._suggest_fn = colors, runner, suggest_fn
        self._on_submit, self._on_select, self._on_locate = on_submit, on_select, on_locate
        self._debounce = None
        self._items: List[Location] = []
        self._buttons: List[ctk.CTkButton] = []
        self._index = -1
        self._dropdown: Optional[ctk.CTkFrame] = None
        self._channel = f"suggest-{id(self)}"

        self.columnconfigure(1, weight=1)
        ctk.CTkLabel(self, text="", image=glyph("search", 20, colors["text_muted"])).grid(
            row=0, column=0, padx=(16, 4), pady=8)
        self.entry = ctk.CTkEntry(
            self, placeholder_text="Search any city in the world…", height=40, border_width=0,
            fg_color=colors["surface"], text_color=colors["text"], placeholder_text_color=colors["text_muted"],
            font=font(15))
        self.entry.grid(row=0, column=1, sticky="ew", padx=2, pady=6)
        col = 2
        if on_locate:
            self.locate_btn = IconButton(self, colors, "locate", on_locate, size=18, box=40, bg=colors["surface"],
                                         border=False, tooltip="Use my current location")
            self.locate_btn.grid(row=0, column=col, padx=2, pady=6)
            col += 1
        self.search_btn = ctk.CTkButton(
            self, text="Search", width=96, height=40, corner_radius=12, font=font(14, "bold"),
            fg_color=colors["accent"], hover_color=colors["accent_hover"], text_color=colors["on_accent"],
            command=self._submit)
        self.search_btn.grid(row=0, column=col, padx=(4, 8), pady=6)

        e = self.entry
        e.bind("<KeyRelease>", self._on_key, add="+")
        e.bind("<Down>", lambda ev: self._move(1), add="+")
        e.bind("<Up>", lambda ev: self._move(-1), add="+")
        e.bind("<Return>", lambda ev: self._submit(), add="+")
        e.bind("<Escape>", lambda ev: self._hide(), add="+")
        e.bind("<FocusOut>", lambda ev: self.after(180, self._hide), add="+")

    # ------------------------------------------------------------------ public
    def focus(self) -> None:
        self.entry.focus_set()
        self.entry.select_range(0, "end")

    def set_text(self, text: str) -> None:
        self._hide()
        self.entry.delete(0, "end")
        self.entry.insert(0, text)

    def set_busy(self, busy: bool) -> None:
        self.search_btn.configure(state="disabled" if busy else "normal", text="Searching…" if busy else "Search")

    # ------------------------------------------------------------------ events
    def _on_key(self, event) -> None:
        if event.keysym in ("Up", "Down", "Return", "Escape", "Tab", "Left", "Right", "Shift_L", "Shift_R",
                            "Control_L", "Control_R"):
            return
        if self._debounce:
            self.after_cancel(self._debounce)
        text = self.entry.get().strip()
        if len(text) < 2:
            self._hide()
            return
        self._debounce = self.after(S.AUTOCOMPLETE_DEBOUNCE_MS, self._request)

    def _request(self) -> None:
        q = self.entry.get().strip()
        if len(q) < 2:
            return
        self._runner.submit(self._suggest_fn, q, channel=self._channel,
                            on_success=lambda res, q=q: self._show(res, q),
                            on_error=lambda _e: self._hide())

    def _show(self, results: List[Location], query: str) -> None:
        if query != self.entry.get().strip() or not results:
            if not results:
                self._hide()
            return
        self._hide()
        top = self.winfo_toplevel()
        c = self._c
        width = max(240, self.winfo_width() - 16)
        height = len(results) * 40 + 12
        dd = ctk.CTkFrame(top, width=width, height=height, fg_color=c["surface"], corner_radius=14,
                          border_width=1, border_color=c["border"])
        dd.pack_propagate(False)
        self._items, self._buttons, self._index = list(results), [], -1
        for loc in results:
            sub = ", ".join(p for p in (loc.admin1, loc.country) if p and p != loc.name)
            btn = ctk.CTkButton(
                dd, text=f"{loc.name}", anchor="w", height=40, corner_radius=10, fg_color="transparent",
                hover_color=c["accent_soft"], text_color=c["text"], font=font(14, "bold"),
                image=glyph("pin", 16, c["text_muted"]), compound="left",
                command=lambda l=loc: self._choose(l))
            btn.pack(fill="x", padx=6, pady=(6 if loc is results[0] else 0, 6 if loc is results[-1] else 0))
            if sub:
                ctk.CTkLabel(btn, text=sub, font=font(12), text_color=c["text_muted"]).place(relx=1.0, x=-14, rely=0.5, anchor="e")
            self._buttons.append(btn)
        self.update_idletasks()
        x = self.winfo_rootx() - top.winfo_rootx() + 8
        y = self.winfo_rooty() - top.winfo_rooty() + self.winfo_height() + 6
        dd.place(x=x, y=y)
        dd.lift()
        self._dropdown = dd

    def _hide(self) -> None:
        if self._dropdown is not None:
            try:
                self._dropdown.destroy()
            except Exception:  # noqa: BLE001
                pass
            self._dropdown = None
        self._items, self._buttons, self._index = [], [], -1

    def _move(self, step: int):
        if not self._buttons:
            if step > 0:
                self._request()
            return "break"
        self._index = (self._index + step) % len(self._buttons)
        for i, b in enumerate(self._buttons):
            b.configure(fg_color=self._c["accent_soft"] if i == self._index else "transparent")
        return "break"

    def _choose(self, loc: Location) -> None:
        self._hide()
        self.set_text(loc.short_label)
        self._on_select(loc)

    def _submit(self) -> None:
        if 0 <= self._index < len(self._items):
            self._choose(self._items[self._index])
            return
        text = self.entry.get()
        self._hide()
        self._on_submit(text)
