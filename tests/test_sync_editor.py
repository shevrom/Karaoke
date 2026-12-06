from pathlib import Path
import pytest
from karaoke.core.exceptions import LyricsError
from karaoke.core.sync_editor import SyncSession


class FakeSyncBackend:
    def __init__(self) -> None:
        self.pos = 0.0
        self.playing = False

    def load(self, path: Path) -> None: ...
    def play(self) -> None: self.playing = True
    def pause(self) -> None: ...
    def unpause(self) -> None: ...
    def stop(self) -> None: self.playing = False
    def get_position(self) -> float: return self.pos
    def is_active(self) -> bool: return self.playing


def test_sync_session_flow(tmp_path: Path) -> None:
    backend = FakeSyncBackend()
    session = SyncSession("Первое слово\nВторое\n", backend)
    session.start(tmp_path / "song.mp3")

    assert session.current_word() == "Первое"
    assert session.upcoming_words(3) == ["Первое", "слово", "Второе"]

    backend.pos = 1.25
    assert session.mark_word() is True

    backend.pos = 2.50
    assert session.mark_word() is True

    backend.pos = 4.00
    assert session.mark_word() is False  # слова закончились
    assert session.is_finished is True
    assert session.current_word() is None
    assert backend.playing is False

    lrc = session.export_lrc()
    assert lrc == (
        "[00:01.25]<00:01.25>Первое <00:02.50>слово\n"
        "[00:04.00]<00:04.00>Второе\n"
    )


def test_sync_session_errors(tmp_path: Path) -> None:
    with pytest.raises(LyricsError):
        SyncSession("   \n  ", FakeSyncBackend())

    session = SyncSession("Слово", FakeSyncBackend())
    with pytest.raises(LyricsError):
        session.export_lrc()