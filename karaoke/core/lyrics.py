"""Парсер LRC-файлов и синхронизация слов по времени."""
# .lrc специальные файлы, формата:
# [ti:Example Song]
# [ar:Example Artist]
# [00:12.50]Первая строка песни
# [00:17.20]Вторая строка песни
# [00:21.80]Третья строка песни
# сопоставляющие каждой строке песни время аудио ее появления

import re
from .exceptions import LyricsError
from .models import Line, Word

_LINE_RE = re.compile(r"^\[(\d{2}):(\d{2})\.(\d{2,3})](.*)$")
_WORD_RE = re.compile(r"<(\d{2}):(\d{2})\.(\d{2,3})>([^<]*)")


# время в секундах
def _parse_time(minutes: str, seconds: str, ms: str) -> float:
    ms_in_seconds = int(ms) / (1000.0 if len(ms) == 3 else 100.0)
    return int(minutes) * 60 + int(seconds) + ms_in_seconds


def parse_lrc(text: str) -> list[Line]:
    """Разбирает содержимое LRC-файла в список строк со словами."""
    if not text or not text.strip():
        raise LyricsError("Файл с текстом песни пуст.")

    raw_lines: list[tuple[float, str]] = []
    for raw in text.splitlines():
        match = _LINE_RE.match(raw.strip())
        if match:
            start = _parse_time(match.group(1), match.group(2), match.group(3))
            raw_lines.append((start, match.group(4).strip()))

    if not raw_lines:
        raise LyricsError("В файле не найдено строк с таймкодами [MM:SS.xx].")

    raw_lines.sort(key=lambda item: item[0])
    lines: list[Line] = []

    for i, (line_start, body) in enumerate(raw_lines):
        line_end = raw_lines[i + 1][0] if i + 1 < len(raw_lines) else line_start + 5.0
        word_matches = list(_WORD_RE.finditer(body))
        words: list[Word] = []

        if word_matches:
            for j, wm in enumerate(word_matches):
                w_start = _parse_time(wm.group(1), wm.group(2), wm.group(3))
                if j + 1 < len(word_matches):
                    nxt = word_matches[j + 1]
                    w_end = _parse_time(nxt.group(1), nxt.group(2), nxt.group(3))
                else:
                    w_end = line_end
                word_text = wm.group(4).strip()
                if word_text:
                    words.append(Word(text=word_text, start=w_start, end=w_end))
        else:
            parts = body.split()
            if parts:
                step = (line_end - line_start) / len(parts)
                for j, part in enumerate(parts):
                    words.append(Word(
                        text=part,
                        start=line_start + j * step,
                        end=line_start + (j + 1) * step,
                    ))

        lines.append(Line(start=line_start, end=line_end, words=tuple(words)))

    return lines


def find_active_position(lines: list[Line], position: float) -> tuple[int | None, int | None]:
    """Возвращает (индекс_строки, индекс_слова) для заданного времени."""
    for i, line in enumerate(lines):
        if line.start <= position < line.end:
            for j, word in enumerate(line.words):
                if word.start <= position < word.end:
                    return i, j
            return i, None
    return None, None
