"""Matplotlib charts embedded in Tk: theme-aware, gradient fill, hover read-out."""
from __future__ import annotations

from datetime import datetime
from typing import Callable, Optional, Sequence

import customtkinter as ctk
import matplotlib.dates as mdates
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from config import settings as S


def _hour_label(x, _pos=None) -> str:
    dt = mdates.num2date(x)
    return f"{dt.hour % 12 or 12}{'am' if dt.hour < 12 else 'pm'}"


class LineChart(ctk.CTkFrame):
    """Line / bar chart with min-max labels and a hover tooltip."""

    def __init__(self, parent, colors: dict, height: int = 260):
        super().__init__(parent, fg_color="transparent", height=height)
        self._c = colors
        self.fig = Figure(figsize=(7, 2.7), dpi=100)
        self.fig.patch.set_facecolor(colors["surface"])
        self.ax = self.fig.add_subplot(111)
        self.fig.subplots_adjust(left=0.07, right=0.985, top=0.9, bottom=0.14)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        w = self.canvas.get_tk_widget()
        w.configure(bg=colors["surface"], highlightthickness=0, height=height)
        w.pack(fill="both", expand=True)
        self._xs: list = []
        self._ys: list = []
        self._xnums: list = []
        self._fmt: Callable[[float], str] = lambda v: f"{v:.0f}"
        self._xfmt = "%a %I %p"
        self._hover = None
        self._vline = None
        self.canvas.mpl_connect("motion_notify_event", self._on_move)
        self.canvas.mpl_connect("axes_leave_event", self._on_leave)

    # ------------------------------------------------------------------
    def plot(self, xs: Sequence[datetime], ys: Sequence[float], *, kind: str = "line", color: Optional[str] = None,
             fmt: Callable[[float], str] = lambda v: f"{v:.0f}", y_fmt: Optional[Callable[[float], str]] = None,
             hour_ticks: Optional[int] = 3, x_format: str = "%a %I %p", y_min: Optional[float] = None,
             y_max: Optional[float] = None, empty_text: str = "No data yet") -> None:
        c = self._c
        ax = self.ax
        ax.clear()
        ax.set_facecolor(c["surface"])
        for sp in ax.spines.values():
            sp.set_visible(False)
        self._hover = self._vline = None
        color = color or c["accent"]
        if not len(xs):
            ax.text(0.5, 0.5, empty_text, transform=ax.transAxes, ha="center", va="center",
                    color=c["text_muted"], fontsize=12)
            ax.set_xticks([])
            ax.set_yticks([])
            self.canvas.draw_idle()
            return

        self._xs, self._ys, self._fmt, self._xfmt = list(xs), list(ys), fmt, x_format
        self._xnums = [mdates.date2num(x) for x in xs]
        lo, hi = min(ys), max(ys)
        if kind == "bar":
            lo = 0 if y_min is None else y_min
            hi = max(hi, 1) if y_max is None else y_max
        span = (hi - lo) or 1.0
        bottom = lo - span * 0.18 if kind == "line" else 0
        top = hi + span * 0.22

        if kind == "bar":
            ax.bar(self._xnums, ys, width=0.032 if len(xs) <= 30 else 0.5, color=color, alpha=0.9, zorder=3,
                   linewidth=0)
            ax.set_ylim(0, max(top, 10) if y_max is None else y_max * 1.05)
        else:
            ax.plot(self._xnums, ys, color=color, linewidth=2.6, solid_capstyle="round", zorder=4)
            ax.fill_between(self._xnums, ys, bottom, color=color, alpha=0.13, zorder=2, linewidth=0)
            ax.scatter([self._xnums[0]], [ys[0]], s=46, color=c["surface"], edgecolor=color, linewidth=2.4, zorder=5)
            i_hi, i_lo = ys.index(hi) if isinstance(ys, list) else list(ys).index(hi), list(ys).index(lo)
            for i, off in ((i_hi, 11), (i_lo, -17)):
                ax.scatter([self._xnums[i]], [ys[i]], s=26, color=color, zorder=5)
                ax.annotate(fmt(ys[i]), (self._xnums[i], ys[i]), xytext=(0, off), textcoords="offset points",
                            ha="center", fontsize=9, fontweight="bold", color=c["text"], zorder=6)
            ax.set_ylim(bottom, top)

        ax.margins(x=0.02)
        ax.grid(axis="y", color=c["chart_grid"], linewidth=1)
        ax.set_axisbelow(True)
        ax.tick_params(colors=c["text_muted"], labelsize=9, length=0, pad=6)
        yf = y_fmt or fmt
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: yf(v)))
        if hour_ticks:
            ax.xaxis.set_major_locator(mdates.HourLocator(interval=hour_ticks))
            ax.xaxis.set_major_formatter(FuncFormatter(_hour_label))
        else:
            loc = mdates.AutoDateLocator(minticks=3, maxticks=7)
            ax.xaxis.set_major_locator(loc)
            ax.xaxis.set_major_formatter(mdates.AutoDateFormatter(loc))
        self._hover = ax.annotate("", xy=(0, 0), xytext=(12, 14), textcoords="offset points", fontsize=9,
                                  color=c["text"], zorder=10, annotation_clip=False,
                                  bbox=dict(boxstyle="round,pad=0.45", fc=c["surface_alt"], ec=c["border"], lw=1))
        self._hover.set_visible(False)
        self._vline = ax.axvline(self._xnums[0], color=color, linewidth=1, alpha=0.5, zorder=1, linestyle=(0, (3, 3)))
        self._vline.set_visible(False)
        self.canvas.draw_idle()

    # ------------------------------------------------------------------
    def _on_move(self, event) -> None:
        if event.inaxes is not self.ax or not self._xnums or self._hover is None:
            return
        x = event.xdata
        i = min(range(len(self._xnums)), key=lambda k: abs(self._xnums[k] - x))
        self._hover.xy = (self._xnums[i], self._ys[i])
        self._hover.set_text(f"{self._xs[i].strftime(self._xfmt).lstrip('0')}\n{self._fmt(self._ys[i])}")
        self._hover.set_visible(True)
        self._vline.set_xdata([self._xnums[i], self._xnums[i]])
        self._vline.set_visible(True)
        self.canvas.draw_idle()

    def _on_leave(self, _event) -> None:
        if self._hover is not None:
            self._hover.set_visible(False)
            self._vline.set_visible(False)
            self.canvas.draw_idle()

    def destroy(self) -> None:  # make sure Matplotlib releases its Tk bindings
        try:
            self.canvas.get_tk_widget().destroy()
        except Exception:  # noqa: BLE001
            pass
        super().destroy()
