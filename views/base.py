"""Base class shared by all screens."""
from __future__ import annotations

import customtkinter as ctk


class BaseView(ctk.CTkFrame):
    def __init__(self, parent, app, colors: dict):
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.app = app
        self.c = colors

    def on_show(self) -> None:  # called each time the view becomes visible
        pass

    def on_hide(self) -> None:
        pass
