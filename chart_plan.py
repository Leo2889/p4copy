# ═══ chart_plan.py ═══════════════════════════════════════════════════════════
# ЧТО ДЕЛАЕТ : график «цена в Flash ↔ сроки ↔ натуральность» и разбивка по слоям
# ЗАВИСИТ ОТ : numpy, matplotlib, theme, chart_render, bank_plan, bank_crossfade
# ИСПОЛЬЗУЮТ  : ui_plan, tools/features_check
# ──────────────────────────────────────────────────────────────────────
"""Три картинки, которых не было в таблице сравнения.

1. **Кто за что платит.** По X — трудозатраты в неделях, по Y — Flash в Opus
   16 кбит/с, размер кружка — прогноз натуральности. Сразу видно ключевую
   асимметрию документа: дифоны (D) дают универсальность за квартал работы,
   а слова со слотами (B) дешевле и в размере, и в сроках.
2. **Из чего собраны 504 КБ.** Слои §7 стопкой: GSM-ответы, цельные фразы,
   слова. Линия бюджета 800 КБ (1 МБ минус прошивка) и линия дифонов 550 КБ.
3. **Где проваливается стык.** Проверка §8.2: одна и та же склейка 12 мс
   со статичным окном и с выравниванием по питчу.

Всё рисуется на одной фигуре и переиспользует оси: переключение галочек не
должно плодить художников.
"""

from __future__ import annotations

import numpy as np

import bank_crossfade
import bank_plan
import theme
from chart_render import style_axes

#: Цвета вариантов: A — записанное, B — рекомендуемое, D — дорогое.
VARIANT_COLORS = {
    "A": theme.ORIG,
    "B": theme.DIST,
    "C": theme.MUTED,
    "D": theme.WARN,
    "E": theme.OK,
}

#: Куда ставить подпись варианта, чтобы она не легла на соседний кружок:
#: (сдвиг в пикселях, выравнивание по горизонтали).
VARIANT_LABELS = {
    "A": ((10, 4), "left"),
    "B": ((-10, 3), "right"),
    "C": ((0, 12), "center"),
    "D": ((10, 4), "left"),
    "E": ((10, 3), "left"),
}

#: Цвета слоёв. Порядок совпадает с отрисовкой стопки.
LAYER_COLORS = {
    "L0": theme.WARN,     # GSM — самый дорогой слой на единицу пользы
    "L2": theme.DIST,     # цельные фразы
    "L1": theme.OK,       # слова — основная масса
    "L3": theme.ORIG,     # морфемы, включаются по флагу
}


def _ru(value: float, digits: int = 1) -> str:
    """Число с запятой: на графике «-3,1», а не «-3.1»."""
    return f"{value:.{digits}f}".replace(".", ",")


def draw(fig, log_scale: bool = True, with_morphs: bool = False):
    """Рисует все три панели и возвращает их оси."""
    ax_cost, ax_layers, ax_seam = _axes(fig)

    _draw_cost(ax_cost, log_scale=log_scale)
    _draw_layers(ax_layers, with_morphs=with_morphs)
    _draw_seam(ax_seam)
    return ax_cost, ax_layers, ax_seam


def _axes(fig) -> tuple:
    """Создаёт три оси один раз и дальше только переиспользует."""
    if getattr(fig, "_plan_axes", None) is None:
        ax_cost = fig.add_axes((0.088, 0.545, 0.372, 0.375))
        ax_layers = fig.add_axes((0.575, 0.545, 0.395, 0.375))
        ax_seam = fig.add_axes((0.065, 0.085, 0.905, 0.315))
        fig._plan_axes = (ax_cost, ax_layers, ax_seam)
    return fig._plan_axes


# --------------------------------------------------------------- панель 1
def _draw_cost(ax, log_scale: bool = True) -> None:
    """Размер против сроков; размер кружка — прогноз натуральности."""
    ax.clear()
    style_axes(ax, bg=theme.PLOT_BG, grid=theme.GRID, fg=theme.MUTED,
               title="Цена в Flash против трудозатрат (кружок — натуральность)")

    for code, title, lo, hi, nat_lo, nat_hi, size_mb in bank_plan.VARIANTS:
        mid_weeks = (lo + hi) / 2.0
        mid_nat = (nat_lo + nat_hi) / 2.0
        # Площадь кружка ∝ натуральности: 3,3 → маленький, 4,5 → крупный.
        area = 40.0 + (mid_nat - 3.0) * 260.0
        ax.scatter(mid_weeks, size_mb, s=area, color=VARIANT_COLORS[code],
                   alpha=0.9, edgecolor=theme.BG, linewidth=1.0, zorder=4)
        ax.annotate(
            f"{code}\n{mid_nat:.1f}".replace(".", ","),
            (mid_weeks, size_mb), textcoords="offset points", xytext=(0, -1),
            ha="center", va="center", fontsize=6.5, color=theme.BG,
            fontweight="bold", zorder=5,
        )
        offset, align = VARIANT_LABELS[code]
        ax.annotate(title, (mid_weeks, size_mb), textcoords="offset points",
                    xytext=offset, ha=align, va="center", fontsize=6.5,
                    color=theme.MUTED, zorder=5)

    # Горизонтали: 1 МБ внутреннего Flash и ~800 КБ, реально остающиеся под аудио.
    # Подписи обеих линий — одним текстом у правого края: по отдельности они
    # наезжали на кружок A и на заголовок панели.
    ax.axhline(bank_plan.AUDIO_BUDGET_KB / 1024.0, color=theme.ERR, linewidth=1.0,
               linestyle="--", zorder=2)
    ax.axhline(bank_plan.FLASH_KB / 1024.0, color=theme.ERR, linewidth=0.8,
               linestyle=":", zorder=2)
    # Подпись ставим ПОД линией: на самой линии её перечёркивает пунктир.
    ax.annotate("800 КБ под аудио · 1 МБ — весь Flash",
                (25.6, bank_plan.AUDIO_BUDGET_KB / 1024.0 * 0.93), va="top", ha="right",
                fontsize=6.5, color=theme.ERR, zorder=3)

    if log_scale:
        ax.set_yscale("log")
        ax.set_ylim(0.1, 2.6)
        # Мелкие подписи логарифма (2×10⁰, 4×10⁰…) лезут за край фигуры.
        from matplotlib.ticker import NullFormatter
        ax.yaxis.set_minor_formatter(NullFormatter())
    else:
        ax.set_ylim(0.0, 1.35)
    ax.set_xlim(0.5, 26.5)
    ax.set_xlabel("трудозатраты, недели", fontsize=8, color=theme.MUTED)
    ax.set_ylabel("Flash, МБ (Opus 16)", fontsize=8, color=theme.MUTED, labelpad=1)
    ax.tick_params(axis="both", labelsize=7)


# --------------------------------------------------------------- панель 2
def _draw_layers(ax, with_morphs: bool = False) -> None:
    """Стопка слоёв гибрида: из чего складываются 504 КБ."""
    ax.clear()
    style_axes(ax, bg=theme.PLOT_BG, grid=theme.GRID, fg=theme.MUTED,
               title="Гибрид §7 по слоям, КБ (Opus 16 кбит/с)")

    layers = bank_plan.layers(with_morphs)
    total = bank_plan.total_kb(bank_plan.OPUS16, with_morphs)
    left = 0.0
    for layer in layers:
        width = layer.kb(bank_plan.OPUS16)
        ax.barh(0.0, width, left=left, height=0.42, color=LAYER_COLORS[layer.code],
                edgecolor=theme.PLOT_BG, linewidth=1.0, zorder=3,
                label=f"{layer.code} · {layer.units} ед.")
        if width > 40:
            ax.annotate(f"{width:.0f}", (left + width / 2.0, 0.0), ha="center",
                        va="center", fontsize=7, color=theme.BG, fontweight="bold",
                        zorder=4)
        left += width

    # Линии сравнения: бюджет аудио и дифоны из варианта D.
    for value, label, style in (
        (bank_plan.AUDIO_BUDGET_KB, "бюджет 800", "--"),
        (bank_plan.diphones_kb(bank_plan.OPUS16), "дифоны 550", ":"),
    ):
        color = theme.ERR if style == "--" else theme.WARN
        ax.axvline(value, color=color, linewidth=1.0, linestyle=style, zorder=2)
        # Подпись слева от линии: на самой линии её перечёркивает пунктир.
        ax.annotate(label, (value - 8.0, 0.30), ha="right", va="bottom",
                    fontsize=6.5, color=color, zorder=4)

    ax.annotate(f"итого {total:.0f} КБ", (total - 6.0, -0.40), ha="right", va="top",
                fontsize=7.5, color=theme.FG, zorder=4)
    ax.set_xlim(0.0, bank_plan.AUDIO_BUDGET_KB * 1.07)
    ax.set_xticks([0, 200, 400, 600, 800])
    ax.set_ylim(-0.78, 0.80)
    ax.set_yticks([])
    ax.set_ylabel("")
    ax.set_xlabel("КБ", fontsize=8, color=theme.MUTED)
    ax.tick_params(axis="x", labelsize=7)
    ax.legend(loc="upper left", fontsize=6.2, frameon=False,
              labelcolor=theme.MUTED, ncols=3, handlelength=1.2,
              columnspacing=1.0, handletextpad=0.5, borderaxespad=0.15)


# --------------------------------------------------------------- панель 3
def _draw_seam(ax) -> None:
    """Стык 12 мс: статичное окно против выравнивания по питчу."""
    ax.clear()
    data_loss = bank_crossfade.analyse()
    style_axes(ax, bg=theme.PLOT_BG, grid=theme.GRID, fg=theme.MUTED,
               title="Стык 12 мс (§8.2): статичный Hann "
                     f"{_ru(data_loss['static_loss_db'])} дБ → с выравниванием "
                     f"{_ru(data_loss['aligned_loss_db'])} дБ")

    data = bank_crossfade.waves()
    seam = data["first_len"]
    half = int(bank_crossfade.SR * 0.030)          # ±30 мс вокруг стыка
    lo, hi = int(seam - half), int(seam + half)
    t_ms = (np.arange(lo, hi) - seam) / bank_crossfade.SR * 1000.0

    ax.axvspan(0.0, bank_crossfade.OVERLAP_MS, color=theme.GRID, alpha=0.45, zorder=1)
    ax.plot(t_ms, data["static"][lo:hi], color=theme.WARN, linewidth=1.0,
            label="без выравнивания", zorder=3)
    ax.plot(t_ms, data["aligned"][lo:hi], color=theme.DIST, linewidth=1.0,
            label="с выравниванием (PSOLA)", zorder=4)
    ax.annotate("окно перекрытия 12 мс", (bank_crossfade.OVERLAP_MS / 2.0, 0.94),
                xycoords=("data", "axes fraction"), ha="left", va="top",
                fontsize=6.5, color=theme.MUTED, zorder=5)

    ax.set_xlim(-28.0, 28.0)
    ax.set_ylim(-0.62, 0.62)
    ax.set_xlabel("мс от стыка", fontsize=8, color=theme.MUTED)
    ax.set_ylabel("амплитуда", fontsize=8, color=theme.MUTED)
    ax.tick_params(axis="both", labelsize=7)
    ax.legend(loc="lower right", fontsize=6.5, frameon=False,
              labelcolor=theme.MUTED, ncols=2, handlelength=1.2)


def summary(with_morphs: bool = False) -> str:
    """Строка-вывод под окном: главные числа трёх панелей."""
    return (
        f"слои 0–2: {bank_plan.total_kb(bank_plan.OPUS16):.0f} КБ, "
        f"разработка {bank_plan.weeks('E')[0]}–{bank_plan.weeks('E')[1]} нед. · "
        f"дифоны: {bank_plan.diphones_kb(bank_plan.OPUS16):.0f} КБ, "
        f"{bank_plan.weeks('D')[0]}–{bank_plan.weeks('D')[1]} нед. · "
        + bank_crossfade.summary()
    )
