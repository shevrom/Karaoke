import numpy as np
from karaoke.core.evaluator import evaluate_singing
from karaoke.core.models import Line, Word


def _make_tone(freq_hz: float, duration_sec: float, sr: int = 16000) -> np.ndarray:
    t = np.linspace(0, duration_sec, int(sr * duration_sec), endpoint=False)
    signal = 0.5 * np.sin(2 * np.pi * freq_hz * t)
    return (signal * 32767).astype(np.int16)


def test_evaluate_in_tune_and_off_pitch() -> None:
    sr = 16000
    lines = [Line(start=0.0, end=1.0, words=(Word("La", 0.0, 1.0),))]

    good = evaluate_singing(_make_tone(440.0, 1.0, sr=sr), sr, lines)
    assert good.rhythm_score >= 90
    assert good.pitch_score >= 90
    assert good.total >= 90

    # 452.9 Гц — ровно посередине между Ля (440) и Ля# (466.16)
    off_pitch = evaluate_singing(_make_tone(452.9, 1.0, sr=sr), sr, lines)
    assert off_pitch.rhythm_score >= 90
    assert off_pitch.pitch_score <= 20


def test_evaluate_silence_and_empty() -> None:
    sr = 16000
    lines = [Line(start=0.0, end=1.0, words=(Word("La", 0.0, 1.0),))]

    assert evaluate_singing(np.array([], dtype=np.int16), sr, lines).total == 0
    assert evaluate_singing(np.zeros(sr, dtype=np.int16), sr, lines).total == 0