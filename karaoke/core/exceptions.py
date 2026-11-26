class KaraokeError(Exception):
    """Базовая ошибка караоке-плеера."""


class CatalogError(KaraokeError):
    """Ошибка при работе с каталогом песен."""


class LyricsError(KaraokeError):
    """Ошибка чтения или разбора текста песни."""


class AudioError(KaraokeError):
    """Ошибка инициализации или воспроизведения аудио."""