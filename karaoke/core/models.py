"""Модели данных караоке-плеера."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Word:
    """Слово в строке с временем начала и конца (в секундах)."""
    text: str
    start: float
    end: float


@dataclass(frozen=True)
class Line:
    """Строка песни."""
    start: float
    end: float
    words: tuple[Word, ...]


@dataclass(frozen=True)
class Song:
    """Песня из каталога."""
    title: str
    audio_path: Path
    lyrics_path: Path
    backgrounds: tuple[Path, ...] = ()