"""Оценка музыкальности исполнения с помощью библиотеки librosa."""

from dataclasses import dataclass
import librosa
import numpy as np
from .models import Line


@dataclass(frozen=True)
class SingingScore:
    """Результат оценки пения (значения от 0 до 100)."""
    total: int
    rhythm_score: int
    pitch_score: int
    comment: str


def _is_lyric_time(t: float, lines: list[Line]) -> bool:
    return any(line.start <= t < line.end for line in lines)


# RMS — определяет громкость звука.

# YIN — определяет высоту звука (какую ноту поёт человек).

# MIDI — позволяет представить ожидаемую мелодию в виде нот с временными метками
def evaluate_singing(
        samples: np.ndarray, sample_rate: int, lines: list[Line]
) -> SingingScore:
    """Вычисляет оценку пения от 0 до 100 через librosa (RMS + YIN + MIDI)."""
    if samples.size < 2048 or not lines:
        return SingingScore(total=0, rhythm_score=0, pitch_score=0, comment="Недостаточно данных.")

    y = samples.astype(np.float32) / 32768.0
    hop_length = max(256, int(sample_rate * 0.05))  # шаг 50 мс

    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop_length)[0]
    f0 = librosa.yin(
        y,
        fmin=float(librosa.note_to_hz("C2")),
        fmax=float(librosa.note_to_hz("C6")),
        sr=sample_rate,
        frame_length=2048,
        hop_length=hop_length,
    )

    n_frames = min(len(rms), len(f0))
    times = librosa.frames_to_time(np.arange(n_frames), sr=sample_rate, hop_length=hop_length)

    in_lyrics = np.array([_is_lyric_time(float(t), lines) for t in times])
    voiced = rms[:n_frames] > 0.015

    lyric_frames = int(np.sum(in_lyrics))
    sung_in_lyrics = int(np.sum(in_lyrics & voiced))
    if lyric_frames == 0 or sung_in_lyrics == 0:
        return SingingScore(total=0, rhythm_score=0, pitch_score=0, comment="Голос не обнаружен.")

    # 1. Оценка ритма (пение во время строчек, а не в паузах)
    sung_outside = int(np.sum((~in_lyrics) & voiced))
    hit_rate = sung_in_lyrics / lyric_frames
    penalty = (sung_outside / n_frames) * 0.5
    rhythm_score = round(max(0.0, min(1.0, hit_rate * 1.15 - penalty)) * 100)

    # 2. Оценка попадания в музыкальные ноты (отклонение от ближайшей MIDI-ноты)
    active_f0 = f0[:n_frames][in_lyrics & voiced]
    midi = librosa.hz_to_midi(active_f0)
    deviation = np.abs(midi - np.round(midi))  # 0.0 — точная нота, 0.5 — максимально мимо
    pitch_score = round(float(np.mean(np.clip(1.0 - deviation / 0.35, 0.0, 1.0))) * 100)

    total = round(0.45 * rhythm_score + 0.55 * pitch_score)
    if total >= 80:
        comment = "Отличное исполнение!"
    elif total >= 50:
        comment = "Неплохо, но можно точнее!"
    else:
        comment = "Попробуйте петь громче и точнее попадать в ноты."

    return SingingScore(total=total, rhythm_score=rhythm_score, pitch_score=pitch_score, comment=comment)
