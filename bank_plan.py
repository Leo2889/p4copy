# ═══ bank_plan.py ════════════════════════════════════════════════════════════
# ЧТО ДЕЛАЕТ : архитектура голосового банка из сравнения — слои, бюджеты, сроки
# ЗАВИСИТ ОТ : -
# ИСПОЛЬЗУЮТ  : chart_plan, ui_plan, tools/features_check
# ──────────────────────────────────────────────────────────────────────
"""Рекомендация из ``TTS-bank-comparison.md`` как данные, а не как текст.

Документ заканчивается не «размером», а архитектурой из §7: слова со слотами
как основа, готовые файлы для GSM-модема, цельные фразы для самых частых
сообщений, морфемы — только если тест на слух покажет, что без них шаблон
читается криво. Здесь эта архитектура разложена на слои, чтобы её можно было
посчитать и нарисовать.

Все числа — из документа, а не из головы: размер слоя = число единиц ×
длительность единицы × битрейт ÷ 8.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Слои из §7, в порядке сборки. ``included`` — входит ли слой в итоговые
#: 504 КБ: морфемы лежат отдельно, их добавляют только по факту.
@dataclass(frozen=True)
class Layer:
    code: str
    title: str
    units: int
    unit_sec: float
    note: str
    included: bool = True

    def kb(self, kbps: float) -> float:
        """Размер слоя в килобайтах при данном битрейте."""
        return self.units * self.unit_sec * kbps / 8.0


#: §7: 40 фраз GSM (файлы внутрь модема), 240 слов со слотами, 20 цельных
#: сообщений, 170 морфем как необязательный слой.
LAYERS: tuple[Layer, ...] = (
    Layer("L0", "GSM-ответы (готовые файлы)", 40, 2.00,
          "модем не умеет микшировать — только цельные файлы", True),
    Layer("L2", "Частые сообщения целиком", 20, 2.00,
          "цельная запись звучит лучше любой склейки и стоит копейки", True),
    Layer("L1", "Слова + слоты", 240, 0.55,
          "числа с тремя формами согласования, единицы, термины, связки", True),
    Layer("L3", "Морфемы: основа + окончание", 170, 0.50,
          "падежные формы; включать только по результату теста на слух", False),
)

#: Кодеки, между которыми реально выбирают в этом проекте.
OPUS16 = 16.0
OPUS12 = 12.0
ADPCM = 64.0
AMR_NB = 4.75

#: Внутренний Flash M4F и то, что реально остаётся под аудио после прошивки (§6.4).
FLASH_KB = 1024.0
AUDIO_BUDGET_KB = 800.0

#: §8: декодер Opus в RAM и таблица смещений (8 байт на единицу).
DECODER_RAM_KB = (25.0, 60.0)
OFFSET_BYTES = 8

#: Варианты из §4: (код, подпись, недели от, недели до, натуральность от,
#: натуральность до, Flash в Opus 16 кбит/с, МБ).
VARIANTS: tuple[tuple[str, str, int, int, float, float, float], ...] = (
    ("A", "Записанные фразы", 2, 4, 4.2, 4.5, 1.211),
    ("B", "Слова + слоты", 4, 6, 3.8, 4.2, 0.264),
    ("C", "Морфемы", 8, 10, 3.3, 3.8, 0.170),
    ("D", "Дифоны", 16, 24, 3.5, 4.0, 0.550),
    ("E", "Гибрид (§7)", 6, 8, 3.9, 4.3, 0.504),
)


def layers(with_morphs: bool = False) -> list[Layer]:
    """Слои, входящие в сборку. Морфемы — только по флагу."""
    return [layer for layer in LAYERS if layer.included or with_morphs]


def total_kb(kbps: float = OPUS16, with_morphs: bool = False) -> float:
    """Итоговый размер аудио при данном кодеке, КБ."""
    return sum(layer.kb(kbps) for layer in layers(with_morphs))


def total_mb(kbps: float = OPUS16, with_morphs: bool = False) -> float:
    return total_kb(kbps, with_morphs) / 1024.0


def offsets_kb(with_morphs: bool = False) -> float:
    """Таблица смещений: 8 байт на каждую единицу банка."""
    units = sum(layer.units for layer in layers(with_morphs))
    return units * OFFSET_BYTES / 1024.0


def units_total(with_morphs: bool = False) -> int:
    return sum(layer.units for layer in layers(with_morphs))


def diphones_kb(kbps: float = OPUS16, count: int = 2500, sec: float = 0.110) -> float:
    """Дифоны для сравнения: тот же расчёт, другой набор единиц."""
    return count * sec * kbps / 8.0


def budget_left_kb(kbps: float = OPUS16, with_morphs: bool = False) -> float:
    """Сколько из ~800 КБ под аудио остаётся после сборки."""
    return AUDIO_BUDGET_KB - total_kb(kbps, with_morphs)


def fits(kbps: float = OPUS16, with_morphs: bool = False) -> bool:
    return total_kb(kbps, with_morphs) <= AUDIO_BUDGET_KB


def gsm_kb(kbps: float = OPUS16) -> float:
    """Слой 0 отдельно: от него зависит, 160 КБ у вас на GSM или 47."""
    return next(layer for layer in LAYERS if layer.code == "L0").kb(kbps)


def weeks(code: str) -> tuple[int, int]:
    """Трудозатраты варианта из §4."""
    for variant, _title, lo, hi, _n0, _n1, _mb in VARIANTS:
        if variant == code:
            return lo, hi
    raise KeyError(code)


def summary() -> str:
    """Строка-вывод: гибрид против дифонов в одинаковых единицах."""
    hybrid = total_kb(OPUS16)
    diph = diphones_kb(OPUS16)
    lo, hi = weeks("E")
    dlo, dhi = weeks("D")
    return (
        f"слои 0–2 — {hybrid:.0f} КБ (Opus 16) против {diph:.0f} КБ у дифонов; "
        f"разработка {lo}–{hi} нед. против {dlo}–{dhi}, "
        f"запас до бюджета {budget_left_kb(OPUS16):.0f} КБ"
    )


def table(kbps: float = OPUS16) -> list[tuple[str, str, float]]:
    """Строки «слой → КБ» для подписи под графиком."""
    return [(layer.code, layer.title, layer.kb(kbps)) for layer in layers()]


def hardware_checks() -> list[tuple[str, str, bool]]:
    """§8 «что проверить на железе»: пункт, как проверяется, автоматизировано ли.

    Три пункта из пяти нельзя закрыть кодом на этом компьютере: нужен
    стенд с M4F, живые записи диктора и слушатели. Честнее показать это
    явно, чем делать вид, что цифры уже подтверждены.
    """
    return [
        ("Замер CPU декодера Opus на M4F", "стенд, 20-мс кадр, 16 кГц", False),
        ("Калибровка кроссфейда 10–15 мс", "bank_crossfade, расчёт комб-фильтрации", True),
        ("Ударение в склейках (30 худших слов)", "прослушивание записей диктора", False),
        ("Слепой тест натуральности, 15 человек", "A / B / D на 10 фразах", False),
        ("Формат модема: Opus / AMR-WB / PCM", "документация модема и опыт заливки", False),
    ]
