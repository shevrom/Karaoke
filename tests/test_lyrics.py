import pytest
from karaoke.core.exceptions import LyricsError
from karaoke.core.lyrics import find_active_position, parse_lrc


def test_parse_enhanced_lrc() -> None:
    content = (
        "[00:01.00]<00:01.00>Привет <00:02.00>мир\n"
        "[00:04.00]<00:04.00>Пока\n"
    )
    lines = parse_lrc(content)
    assert len(lines) == 2
    assert [w.text for w in lines[0].words] == ["Привет", "мир"]
    assert find_active_position(lines, 1.5) == (0, 0)
    assert find_active_position(lines, 2.5) == (0, 1)
    assert find_active_position(lines, 4.5) == (1, 0)
    assert find_active_position(lines, 0.2) == (None, None)


def test_parse_plain_lrc_fallback() -> None:
    lines = parse_lrc("[00:00.00]Раз два\n[00:04.00]Три\n")
    assert len(lines[0].words) == 2
    assert find_active_position(lines, 0.5) == (0, 0)
    assert find_active_position(lines, 2.5) == (0, 1)


def test_parse_invalid_lrc() -> None:
    with pytest.raises(LyricsError):
        parse_lrc("")
    with pytest.raises(LyricsError):
        parse_lrc("просто текст без таймкодов")