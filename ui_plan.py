# ═══ ui_plan.py ══════════════════════════════════════════════════════════════
# ЧТО ДЕЛАЕТ : окно «план банка» — цена/сроки, слои гибрида, стык 12 мс
# ЗАВИСИТ ОТ : chart_plan, bank_plan, theme, ui_dpi, logging_setup, matplotlib
# ИСПОЛЬЗУЮТ  : run.py (--plan), ui_launcher (кнопка)
# ──────────────────────────────────────────────────────────────────────
"""Отдельное окно под архитектуру из сравнения (§7) и проверку стыка (§8.2).

Почему отдельное окно: в главных трёх сравниваются GUI-библиотеки на одном и
том же потоке данных, а здесь данные другие — бюджет голосового банка. Окно
«бюджета» (``ui_bank``) отвечает на вопрос «сколько весит вариант», это окно —
на вопрос «что выбрать и чем заплатим»: сроки, натуральность, слои и стык.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import bank_plan
import chart_plan
import logging_setup
import theme
import ui_dpi

LOG = logging_setup.logger


class PlanWindow(tk.Tk):
    """Три панели: цена против сроков, слои гибрида, стык 12 мс."""

    def __init__(self) -> None:
        super().__init__()
        self._screen = ui_dpi.apply_tk(self)
        self.title(f"{theme.APP_TITLE} — план голосового банка")
        self.configure(bg=theme.BG)
        self.geometry(
            f"{ui_dpi.scaled(1180, self._screen.scale)}"
            f"x{ui_dpi.scaled(760, self._screen.scale)}"
        )

        self.var_log = tk.BooleanVar(value=True)
        self.var_morphs = tk.BooleanVar(value=False)
        self.var_hint = tk.StringVar(value=chart_plan.summary())

        self._build_styles()
        self._build()
        self._render()
        LOG.info("Открыт график плана голосового банка")

    # --------------------------------------------------------------- стили
    def _build_styles(self) -> None:
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure(".", background=theme.BG, foreground=theme.FG,
                     font=("Segoe UI", 9))
        st.configure("TFrame", background=theme.BG)
        st.configure("TLabel", background=theme.BG, foreground=theme.FG)
        st.configure("Head.TLabel", background=theme.BG, foreground=theme.FG,
                     font=("Segoe UI", 9, "bold"))
        st.configure("Hint.TLabel", background=theme.BG, foreground=theme.MUTED,
                     font=("Segoe UI", 8))
        st.configure("TCheckbutton", background=theme.BG, foreground=theme.FG)
        st.map("TCheckbutton", background=[("active", theme.BG)])

    # ------------------------------------------------------------ построение
    def _build(self) -> None:
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        head = ttk.Frame(self, style="TFrame")
        head.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 6))
        ttk.Label(head, text="План голосового банка", style="Head.TLabel").pack(side="left")
        ttk.Checkbutton(head, text="слой 3: морфемы",
                        variable=self.var_morphs,
                        command=self._render).pack(side="right", padx=(10, 0))
        ttk.Checkbutton(head, text="логарифмическая шкала",
                        variable=self.var_log,
                        command=self._render).pack(side="right")

        frame = tk.Frame(self, bg=theme.PLOT_BG, bd=0,
                         highlightthickness=1, highlightbackground=theme.BORDER,
                         highlightcolor=theme.BORDER)
        frame.grid(row=1, column=0, sticky="nsew", padx=14)
        self.fig = Figure(figsize=(10.6, 6.0), dpi=96 * self._screen.scale,
                          facecolor=theme.PLOT_BG)
        self.canvas = FigureCanvasTkAgg(self.fig, master=frame)
        widget = self.canvas.get_tk_widget()
        widget.configure(bg=theme.PLOT_BG, highlightthickness=0, bd=0)
        widget.pack(fill="both", expand=True)

        ttk.Label(self, textvariable=self.var_hint, style="Hint.TLabel",
                  wraplength=1120, justify="left").grid(
            row=2, column=0, sticky="w", padx=14, pady=(8, 2))
        ttk.Label(
            self,
            text="Числа — из сравнения вариантов (TTS-bank-comparison.md): размер = "
                 "единицы × длительность × битрейт ÷ 8, натуральность — прогноз 3–5, "
                 "стык — расчёт комб-фильтрации, а не прослушивание.",
            style="Hint.TLabel", wraplength=1120, justify="left",
        ).grid(row=3, column=0, sticky="w", padx=14, pady=(0, 12))

    # -------------------------------------------------------------- отрисовка
    def _render(self) -> None:
        with_morphs = bool(self.var_morphs.get())
        chart_plan.draw(self.fig, log_scale=bool(self.var_log.get()),
                        with_morphs=with_morphs)
        self.var_hint.set(chart_plan.summary(with_morphs=with_morphs)
                          + f" · единиц в банке: {bank_plan.units_total(with_morphs)}")
        self.canvas.draw_idle()


def main(argv: list[str] | None = None) -> int:
    logging_setup.setup("logs", level="INFO")
    PlanWindow().mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
