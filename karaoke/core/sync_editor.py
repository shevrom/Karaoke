"""Логика интерактивной разметки таймингов слов для новых песен."""

from pathlib import Path
from .exceptions import LyricsError
from .player import AudioBackend


def _format_ts(seconds: float) -> str:
    total_cs = max(0, round(seconds * 100))
    minutes, rem = divmod(total_cs, 6000)
    secs, cs = divmod(rem, 100)
    return f"{minutes:02d}:{secs:02d}.{cs:02d}"


class SyncSession:
    """Сессия пословной разметки текста под музыку."""

    def __init__(self, raw_text: str, backend: AudioBackend) -> None:
        self._lines: list[list[str]] = [
            line.split() for line in raw_text.splitlines() if line.strip()
        ]
        if not self._lines:
            raise LyricsError("Введите текст песни (хотя бы одно слово).")

        self._backend = backend
        self._timed: list[list[tuple[str, float]]] = [[] for _ in self._lines]
        self._line_idx = 0
        self._word_idx = 0
        self._last_time = 0.0
        self._started = False

    def start(self, audio_path: Path) -> None:
        """Загружает аудиофайл и начинает воспроизведение для разметки."""
        self._backend.stop()
        self._backend.load(audio_path)
        self._backend.play()
        self._started = True

    @property
    def is_finished(self) -> bool:
        return self._line_idx >= len(self._lines)

    def current_word(self) -> str | None:
        """Возвращает слово, которое нужно отметить следующим."""
        if self.is_finished:
            return None
        return self._lines[self._line_idx][self._word_idx]

    def upcoming_words(self, count: int = 5) -> list[str]:
        """Возвращает несколько следующих слов для подсказки пользователю."""
        result: list[str] = []
        li, wi = self._line_idx, self._word_idx
        while li < len(self._lines) and len(result) < count:
            if wi < len(self._lines[li]):
                result.append(self._lines[li][wi])
                wi += 1
            else:
                li += 1
                wi = 0
        return result

    def mark_word(self) -> bool:
        """Фиксирует текущее время для активного слова и переходит к следующему."""
        if not self._started or self.is_finished:
            return False

        t = max(self._last_time, self._backend.get_position())
        self._last_time = t
        word = self._lines[self._line_idx][self._word_idx]
        self._timed[self._line_idx].append((word, t))

        self._word_idx += 1
        if self._word_idx >= len(self._lines[self._line_idx]):
            self._line_idx += 1
            self._word_idx = 0

        if self.is_finished:
            self._backend.stop()
        return not self.is_finished

    def export_lrc(self) -> str:
        """Генерирует текст в формате Enhanced LRC."""
        out_lines: list[str] = []
        for line_items in self._timed:
            if not line_items:
                continue
            line_start = _format_ts(line_items[0][1])
            words_part = " ".join(f"<{_format_ts(t)}>{w}" for w, t in line_items)
            out_lines.append(f"[{line_start}]{words_part}")

        if not out_lines:
            raise LyricsError("Не отмечено ни одного слова.")
        return "\n".join(out_lines) + "\n"