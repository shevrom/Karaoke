"""Логика воспроизведения караоке и звуковой бэкенд."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .exceptions import AudioError, LyricsError
from .lyrics import find_active_position, parse_lrc
from .models import Line, Song


class AudioBackend(Protocol):
    """Интерфейс звукового движка."""

    def load(self, path: Path) -> None: ...
    def play(self) -> None: ...
    def pause(self) -> None: ...
    def unpause(self) -> None: ...
    def stop(self) -> None: ...
    def get_position(self) -> float: ...
    def is_active(self) -> bool: ...


class PygameBackend:
    """Реализация звукового движка через pygame.mixer.music."""

    def __init__(self) -> None:
        import pygame

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error as exc:
            raise AudioError(f"Ошибка инициализации звука: {exc}") from exc
        self._pygame = pygame

    def load(self, path: Path) -> None:
        if not path.exists():
            raise AudioError(f"Аудиофайл не найден: {path}")
        try:
            self._pygame.mixer.music.load(str(path))
        except self._pygame.error as exc:
            raise AudioError(f"Не удалось загрузить '{path.name}': {exc}") from exc

    def play(self) -> None:
        self._pygame.mixer.music.play()

    def pause(self) -> None:
        self._pygame.mixer.music.pause()

    def unpause(self) -> None:
        self._pygame.mixer.music.unpause()

    def stop(self) -> None:
        self._pygame.mixer.music.stop()

    def get_position(self) -> float:
        pos_ms = self._pygame.mixer.music.get_pos()
        return max(0.0, pos_ms / 1000.0)

    def is_active(self) -> bool:
        return bool(self._pygame.mixer.music.get_busy())


def pick_background(
    backgrounds: tuple[Path, ...], position: float, interval: float = 5.0
) -> Path | None:
    """Выбирает текущую картинку для слайд-шоу в зависимости от времени трека."""
    if not backgrounds:
        return None
    idx = int(max(0.0, position) // interval) % len(backgrounds)
    return backgrounds[idx]


@dataclass(frozen=True)
class PlayerState:
    """Текущее состояние плеера для отображения в UI."""

    song: Song | None
    lines: list[Line]
    position: float
    line_index: int | None
    word_index: int | None
    background_path: Path | None
    is_paused: bool
    is_finished: bool


class KaraokePlayer:
    """Контроллер караоке: загружает песню, управляет паузой и синхронизацией."""

    def __init__(self, backend: AudioBackend, slide_interval: float = 5.0) -> None:
        self._backend = backend
        self._slide_interval = slide_interval
        self._song: Song | None = None
        self._lines: list[Line] = []
        self._paused = False
        self._stopped = True

    def load_and_play(self, song: Song) -> None:
        """Загружает текст и аудио выбранной песни и сразу запускает."""
        self.stop()
        try:
            text = song.lyrics_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise LyricsError(f"Не удалось прочитать текст '{song.lyrics_path.name}': {exc}") from exc

        self._lines = parse_lrc(text)
        self._backend.load(song.audio_path)
        self._song = song
        self._paused = False
        self._stopped = False
        self._backend.play()

    def toggle_pause(self) -> None:
        """Переключает паузу, если трек загружен."""
        if not self._song or self._stopped:
            return
        if self._paused:
            self._backend.unpause()
            self._paused = False
        else:
            self._backend.pause()
            self._paused = True

    def stop(self) -> None:
        """Останавливает воспроизведение."""
        self._paused = False
        self._stopped = True
        self._backend.stop()

    def get_state(self) -> PlayerState:
        """Возвращает текущее состояние: строку, слово, слайд и статус."""
        pos = self._backend.get_position()
        line_idx, word_idx = find_active_position(self._lines, pos)
        bg = pick_background(self._song.backgrounds, pos, self._slide_interval) if self._song else None
        finished = (
            self._song is not None
            and not self._stopped
            and not self._paused
            and not self._backend.is_active()
        )
        return PlayerState(
            song=self._song,
            lines=self._lines,
            position=pos,
            line_index=line_idx,
            word_index=word_idx,
            background_path=bg,
            is_paused=self._paused,
            is_finished=finished,
        )