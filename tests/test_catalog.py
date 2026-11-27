from pathlib import Path
import pytest
from karaoke.core.catalog import load_catalog
from karaoke.core.exceptions import CatalogError


def test_load_catalog_success(tmp_path: Path) -> None:
    s1 = tmp_path / "01_Test_Song"
    s1.mkdir()
    (s1 / "track.mp3").write_bytes(b"mp3")
    (s1 / "text.lrc").write_text("[00:00.00]Hi", encoding="utf-8")
    (s1 / "bg.jpg").write_bytes(b"img")

    s2 = tmp_path / "02_No_Cover"
    s2.mkdir()
    (s2 / "track.wav").write_bytes(b"wav")
    (s2 / "text.lrc").write_text("[00:00.00]Yo", encoding="utf-8")

    # Неполная папка должна игнорироваться
    broken = tmp_path / "03_Incomplete"
    broken.mkdir()
    (broken / "only.mp3").write_bytes(b"mp3")

    songs = load_catalog(tmp_path)
    assert len(songs) == 2
    assert songs[0].title == "01 Test Song"
    assert songs[0].background_path is not None
    assert songs[1].background_path is None


def test_load_catalog_errors(tmp_path: Path) -> None:
    with pytest.raises(CatalogError):
        load_catalog(tmp_path / "missing")

    with pytest.raises(CatalogError):
        load_catalog(tmp_path)  # пустая папка без песен