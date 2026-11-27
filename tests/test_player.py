from pathlib import Path
import pytest
from karaoke.core.exceptions import LyricsError
from karaoke.core.models import Song
from karaoke.core.player import KaraokePlayer


class FakeBackend:
    def __init__(self) -> None:
        self.pos = 0.0
        self.playing = False
        self.paused = False

    def load(self, path: Path) -> None:
        self.loaded = path

    def play(self) -> None:
        self.playing = True
        self.paused = False

    def pause(self) -> None:
        self.paused = True

    def unpause(self) -> None:
        self.paused = False

    def stop(self) -> None:
        self.playing = False
        self.paused = False
        self.pos = 0.0

    def get_position(self) -> float:
        return self.pos

    def is_active(self) -> bool:
        return self.playing


def test_player_flow(tmp_path: Path) -> None:
    lrc = tmp_path / "song.lrc"
    lrc.write_text("[00:01.00]<00:01.00>Раз <00:02.00>два\n", encoding="utf-8")
    mp3 = tmp_path / "song.mp3"
    mp3.write_bytes(b"fake")

    song = Song(title="Test", audio_path=mp3, lyrics_path=lrc)
    backend = FakeBackend()
    player = KaraokePlayer(backend)

    # Пауза до загрузки ничего не ломает
    player.toggle_pause()

    player.load_and_play(song)
    assert backend.playing is True

    backend.pos = 2.2
    state = player.get_state()
    assert state.line_index == 0
    assert state.word_index == 1  # слово "два"

    player.toggle_pause()
    assert player.get_state().is_paused is True
    player.toggle_pause()
    assert player.get_state().is_paused is False

    player.stop()
    assert backend.playing is False


def test_player_missing_lyrics(tmp_path: Path) -> None:
    song = Song(title="Bad", audio_path=tmp_path / "a.mp3", lyrics_path=tmp_path / "missing.lrc")
    player = KaraokePlayer(FakeBackend())
    with pytest.raises(LyricsError):
        player.load_and_play(song)