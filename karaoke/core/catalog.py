"""Загрузка и валидация каталога песен."""

from pathlib import Path
from .exceptions import CatalogError
from .models import Song

AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def _find_first(folder: Path, extensions: set[str]) -> Path | None:
    for item in sorted(folder.iterdir()):
        if item.is_file() and item.suffix.lower() in extensions:
            return item
    return None


def load_catalog(catalog_dir: Path) -> list[Song]:
    """Читает каталог песен и возвращает отсортированный список треков."""
    if not catalog_dir.exists() or not catalog_dir.is_dir():
        raise CatalogError(f"Папка каталога не найдена: {catalog_dir}")

    songs: list[Song] = []
    for entry in sorted(catalog_dir.iterdir()):
        if not entry.is_dir():
            continue

        audio = _find_first(entry, AUDIO_EXTENSIONS)
        lyrics = _find_first(entry, {".lrc"})
        if not audio or not lyrics:
            continue

        bg = _find_first(entry, IMAGE_EXTENSIONS)
        title = entry.name.replace("_", " ")
        songs.append(Song(title=title, audio_path=audio, lyrics_path=lyrics, background_path=bg))

    if not songs:
        raise CatalogError(
            f"В папке '{catalog_dir}' не найдено ни одной песни "
            "(в подпапке должны быть аудиофайл и файл .lrc)."
        )

    return songs