# ═══ bank_crossfade.py ═══════════════════════════════════════════════════════
# ЧТО ДЕЛАЕТ : считает провал на стыке двух записей — проверка §8.2 сравнения
# ЗАВИСИТ ОТ : numpy
# ИСПОЛЬЗУЮТ  : chart_plan, tools/features_check
# ──────────────────────────────────────────────────────────────────────
"""Почему статичный кроссфейд 12 мс слышно, а выравнивание по питчу — нет.

В сравнении (§8.2) сказано: «статичный Hann даёт комб-фильтрацию на озвученных
стыках, нужен выравниватель питча (PSOLA) или подбор окна по нулевому
пересечению». Это проверяемо без железа: если второй фрагмент начинается не в
той фазе, то в середине перекрытия два колебания гасят друг друга, и на слух
это щелчок или «провал» посреди слова.

Модель простая и честная: гармонический сигнал с основным тоном 118 Гц
(низкий мужской голос), 8 гармоник, 16 кГц, перекрытие 12 мс. Второй фрагмент
— та же волна, сдвинутая во времени на произвольную долю периода, как вторая
запись того же слога. Считается потеря энергии в перекрытии относительно
«идеальной» склейки фрагмента с самим собой.

Чего здесь нет: натуральности. Модель показывает только масштаб провала —
окончательная калибровка окна всё равно делается на живых записях.
"""

from __future__ import annotations

import numpy as np

#: Частота дискретизации — ниже 16 кГц речь, по условию, не разборчива.
SR = 16_000
#: Основной тон: типичный низкий мужской голос.
F0 = 118.0
#: Длина перекрытия из §8.2.
OVERLAP_MS = 12.0
#: Длина одного фрагмента: десятые доли секунды, как у слога.
SEGMENT_MS = 140.0


def voiced(f0: float = F0, ms: float = SEGMENT_MS, delay: int = 0,
           harmonics: int = 8) -> np.ndarray:
    """Озвученный фрагмент: сумма гармоник с падающей амплитудой.

    ``delay`` — сдвиг во времени в сэмплах. Именно сдвиг, а не произвольная
    фаза каждой гармоники: вторая запись того же слога отличается задержкой,
    и все гармоники сдвигаются на одну и ту же величину.
    """
    n = int(SR * ms / 1000.0)
    t = np.arange(n) / SR
    signal = np.zeros(n)
    for k in range(1, harmonics + 1):
        signal += np.sin(2.0 * np.pi * f0 * k * t) / k
    signal = signal / np.max(np.abs(signal)) * 0.5
    return np.roll(signal, delay) if delay else signal


def _best_lag(head: np.ndarray, second: np.ndarray, period_samples: int) -> int:
    """Сдвиг второго фрагмента, при котором его пики совпадают с первым.

    Так делает PSOLA: перед перекрытием пики основного тона ставятся друг
    на друга, и складываются уже синфазные колебания.
    """
    span = max(1, min(period_samples, head.size))
    best_lag, best_score = 0, -np.inf
    for lag in range(period_samples):
        score = float(np.dot(head[:span], np.roll(second, lag)[:span]))
        if score > best_score:
            best_lag, best_score = lag, score
    return best_lag


def crossfade(first: np.ndarray, second: np.ndarray, overlap_ms: float = OVERLAP_MS,
              aligned: bool = False) -> tuple[np.ndarray, slice]:
    """Склеивает два фрагмента с перекрытием по Ханну.

    Возвращает склейку и срез перекрытия — именно там возникает комб-фильтрация.
    ``aligned=True`` выравнивает фазу перед склейкой, как PSOLA.
    """
    n = int(SR * overlap_ms / 1000.0)
    n = min(n, first.size, second.size)
    if aligned:
        period = max(1, int(round(SR / F0)))
        # Выравниваем по той части первого фрагмента, которая попадёт в перекрытие.
        second = np.roll(second, _best_lag(first[-n:], second, period))

    ramp = np.linspace(0.0, 1.0, n, endpoint=False)
    fade_out = np.cos(0.5 * np.pi * ramp) ** 2      # Ханн, равная мощность
    fade_in = np.sin(0.5 * np.pi * ramp) ** 2

    out = np.concatenate([first, second[n:].copy()])
    out[first.size - n:first.size] = first[-n:] * fade_out + second[:n] * fade_in
    return out, slice(first.size - n, first.size)


def _energy(signal: np.ndarray) -> float:
    return float(np.sum(np.square(signal)))


def _loss_db(overlap: np.ndarray, reference: np.ndarray) -> float:
    """Потеря энергии перекрытия относительно идеальной склейки, дБ."""
    return 10.0 * np.log10(max(_energy(overlap), 1e-12) / max(_energy(reference), 1e-12))


def analyse(delay_fraction: float = 0.5, overlap_ms: float = OVERLAP_MS) -> dict[str, float]:
    """Сравнивает статичный кроссфейд и кроссфейд с выравниванием фазы.

    ``delay_fraction`` — на сколько периодов сдвинут второй фрагмент.
    По умолчанию половина периода: две синусоиды в противофазе, худший случай.
    """
    period = SR / F0
    delay = int(round(period * delay_fraction))
    first = voiced()
    second = voiced(delay=delay)

    reference, ref_slice = crossfade(first, first, overlap_ms, aligned=False)
    static, static_slice = crossfade(first, second, overlap_ms, aligned=False)
    aligned, aligned_slice = crossfade(first, second, overlap_ms, aligned=True)

    static_loss = _loss_db(static[static_slice], reference[ref_slice])
    aligned_loss = _loss_db(aligned[aligned_slice], reference[ref_slice])

    return {
        "delay_samples": float(delay),
        "static_loss_db": float(static_loss),
        "aligned_loss_db": float(aligned_loss),
        # Насколько выравнивание возвращает уровень: главное число проверки.
        "recovered_db": float(aligned_loss - static_loss),
        "static_peak": float(np.max(np.abs(static[static_slice]))),
        "aligned_peak": float(np.max(np.abs(aligned[aligned_slice]))),
    }


def waves(overlap_ms: float = OVERLAP_MS) -> dict[str, np.ndarray]:
    """Обе склейки целиком — для графика «вот тут и проваливается»."""
    period = SR / F0
    first = voiced()
    second = voiced(delay=int(round(period * 0.5)))
    static, static_slice = crossfade(first, second, overlap_ms, aligned=False)
    aligned, aligned_slice = crossfade(first, second, overlap_ms, aligned=True)
    return {
        "static": static,
        "aligned": aligned,
        "window": np.array([static_slice.start, static_slice.stop], dtype=float),
        "first_len": float(first.size),
    }


def summary() -> str:
    """Строка под графиком: сколько дБ съедает статичный кроссфейд."""
    data = analyse()
    def ru(value: float) -> str:
        return f"{value:.1f}".replace(".", ",")

    return (
        f"перекрытие {OVERLAP_MS:.0f} мс, сдвиг {data['delay_samples']:.0f} сэмпл: "
        f"статичный Hann {ru(data['static_loss_db'])} дБ → "
        f"с выравниванием по питчу {ru(data['aligned_loss_db'])} дБ "
        f"(возврат {ru(data['recovered_db'])} дБ)"
    )
