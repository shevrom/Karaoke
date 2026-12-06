"""Точка входа караоке-плеера."""

import argparse
import sys
import traceback
from pathlib import Path

from karaoke.core.catalog import load_catalog
from karaoke.core.exceptions import KaraokeError
from karaoke.core.player import KaraokePlayer, PygameBackend
from karaoke.ui.gui import KaraokeGUI


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Разбирает аргументы командной строки."""
    parser = argparse.ArgumentParser(
        prog="karaoke",
        description="Простой караоке-плеер с каталогом песен, фоном и пословной подсветкой.",
    )
    parser.add_argument(
        "-c",
        "--catalog",
        type=Path,
        default=Path("songs"),
        help="Путь к папке с песнями (по умолчанию: ./songs)",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Показывать полный Traceback при возникновении ошибок",
    )
    return parser.parse_args(argv)


def main() -> int:
    """Запускает приложение и перехватывает ошибки."""
    args = parse_args()
    try:
        songs = load_catalog(args.catalog)
        backend = PygameBackend()
        player = KaraokePlayer(backend)
        app = KaraokeGUI(songs=songs, player=player, backend=backend, debug=args.debug)
        app.run()
        return 0
    except KaraokeError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        if args.debug:
            traceback.print_exc()
        return 1
    except Exception as exc:
        print(f"Непредвиденная ошибка: {exc}", file=sys.stderr)
        if args.debug:
            traceback.print_exc()
        return 2


if __name__ == "__main__":
    sys.exit(main())