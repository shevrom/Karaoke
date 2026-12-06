from pathlib import Path
import pytest
from karaoke.core.exceptions import LyricsError
from karaoke.core.models import Song
from karaoke.core.player import KaraokePlayer, pick_background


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


def test_player_flow_and_slideshow(tmp_path: Path) -> None:
    lrc = tmp_path / "song.lrc"
    lrc.write_text("[00:01.00]<00:01.00>Раз <00:02.00>два\n", encoding="utf-8")
    mp3 = tmp_path / "song.mp3"
    mp3.write_bytes(b"fake")
    bg1, bg2 = tmp_path / "1.jpg", tmp_path / "2.jpg"

    song = Song(title="Test", audio_path=mp3, lyrics_path=lrc, backgrounds=(bg1, bg2))
    backend = FakeBackend()
    player = KaraokePlayer(backend, slide_interval=5.0)

    player.toggle_pause()
    player.load_and_play(song)

    backend.pos = 2.2
    state = player.get_state()
    assert state.line_index == 0
    assert state.word_index == 1
    assert state.background_path == bg1

    backend.pos = 6.0
    assert player.get_state().background_path == bg2

    player.toggle_pause()
    assert player.get_state().is_paused is True
    player.toggle_pause()
    assert player.get_state().is_paused is False

    # Имитируем естественное завершение трека
    backend.playing = False
    assert player.get_state().is_finished is True

    player.stop()
    assert pick_background((), 1.0) is None


def test_player_missing_lyrics(tmp_path: Path) -> None:
    song = Song(title="Bad", audio_path=tmp_path / "a.mp3", lyrics_path=tmp_path / "missing.lrc")
    player = KaraokePlayer(FakeBackend())
    with pytest.raises(LyricsError):
        player.load_and_play(song)