"""Графический интерфейс караоке-плеера на Tkinter."""

import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import messagebox
import traceback

from PIL import Image, ImageTk

from karaoke.core.exceptions import KaraokeError
from karaoke.core.models import Line, Song
from karaoke.core.player import KaraokePlayer, PlayerState


class KaraokeGUI:
    """Главное окно караоке-плеера."""

    def __init__(self, songs: list[Song], player: KaraokePlayer, debug: bool = False) -> None:
        self._songs = songs
        self._player = player
        self._debug = debug
        self._bg_photo: ImageTk.PhotoImage | None = None
        self._bg_source: Image.Image | None = None

        self._root = tk.Tk()
        self._root.title("Караоке-плеер")
        self._root.geometry("950x560")
        self._root.minsize(700, 420)
        self._root.report_callback_exception = self._handle_tk_exception

        self._font_main = tkfont.Font(family="Arial", size=24, weight="bold")
        self._font_side = tkfont.Font(family="Arial", size=15)

        self._build_layout()
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_layout(self) -> None:
        # Левая панель — каталог песен
        left = tk.Frame(self._root, width=230, bg="#1e1e1e")
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)

        tk.Label(
            left, text="Каталог песен", bg="#1e1e1e", fg="white", font=("Arial", 12, "bold")
        ).pack(pady=8)

        self._listbox = tk.Listbox(
            left, bg="#2b2b2b", fg="white", selectbackground="#007acc", activestyle="none"
        )
        self._listbox.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        for song in self._songs:
            self._listbox.insert(tk.END, song.title)
        self._listbox.bind("<Double-Button-1>", lambda _e: self._play_selected())

        tk.Button(left, text="Играть выбранную", command=self._play_selected).pack(
            fill=tk.X, padx=8, pady=(0, 8)
        )

        # Правая панель — экран караоке + кнопки управления
        right = tk.Frame(self._root, bg="#121212")
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self._canvas = tk.Canvas(right, bg="#121212", highlightthickness=0)
        self._canvas.pack(fill=tk.BOTH, expand=True)
        self._canvas.bind("<Configure>", lambda _e: self._refresh_background())

        controls = tk.Frame(right, bg="#1e1e1e", height=48)
        controls.pack(fill=tk.X, side=tk.BOTTOM)

        tk.Button(controls, text="Пауза / Продолжить", command=self._toggle_pause).pack(
            side=tk.LEFT, padx=8, pady=8
        )
        tk.Button(controls, text="Стоп", command=self._stop).pack(side=tk.LEFT, padx=4, pady=8)

        self._status_var = tk.StringVar(value="Выберите песню из каталога")
        tk.Label(controls, textvariable=self._status_var, bg="#1e1e1e", fg="#cccccc").pack(
            side=tk.RIGHT, padx=12
        )

    def _play_selected(self) -> None:
        selection = self._listbox.curselection()
        if not selection:
            messagebox.showinfo("Подсказка", "Сначала выберите песню из списка слева.")
            return
        song = self._songs[selection[0]]
        try:
            self._player.load_and_play(song)
            self._load_background(song.background_path)
        except KaraokeError as exc:
            self._show_error(str(exc))

    def _toggle_pause(self) -> None:
        self._player.toggle_pause()

    def _stop(self) -> None:
        self._player.stop()

    def _load_background(self, path: Path | None) -> None:
        self._bg_source = None
        self._bg_photo = None
        if path and path.exists():
            try:
                self._bg_source = Image.open(path).convert("RGB")
            except OSError:
                self._bg_source = None
        self._refresh_background()

    def _refresh_background(self) -> None:
        if not self._bg_source:
            self._bg_photo = None
            return
        w = max(1, self._canvas.winfo_width())
        h = max(1, self._canvas.winfo_height())
        resized = self._bg_source.resize((w, h), Image.Resampling.LANCZOS)
        self._bg_photo = ImageTk.PhotoImage(resized)

    def _draw_text_with_shadow(
        self, x: float, y: float, text: str, font: tkfont.Font, color: str, anchor: str = "center"
    ) -> None:
        self._canvas.create_text(x + 2, y + 2, text=text, font=font, fill="black", anchor=anchor)
        self._canvas.create_text(x, y, text=text, font=font, fill=color, anchor=anchor)

    def _draw_active_line(self, line: Line, word_index: int | None, cx: float, y: float) -> None:
        full_text = " ".join(w.text for w in line.words)
        total_w = self._font_main.measure(full_text)
        x = cx - total_w / 2

        for j, word in enumerate(line.words):
            if word_index is not None and j == word_index:
                color = "#FFD700"  # текущее слово — ярко-золотое
            elif word_index is not None and j < word_index:
                color = "#7CFC00"  # уже спетое слово — светло-зеленое
            else:
                color = "#FFFFFF"  # следующее слово — белое

            self._draw_text_with_shadow(x, y, word.text, self._font_main, color, anchor="w")
            x += self._font_main.measure(word.text + " ")

    def _render(self, state: PlayerState) -> None:
        self._canvas.delete("all")
        w = self._canvas.winfo_width()
        h = self._canvas.winfo_height()
        cx, cy = w / 2, h / 2

        if self._bg_photo:
            self._canvas.create_image(0, 0, image=self._bg_photo, anchor="nw")

        if not state.song:
            self._draw_text_with_shadow(cx, cy, "Выберите песню слева", self._font_main, "white")
            return

        status = "Пауза" if state.is_paused else "Играет"
        self._status_var.set(f"{state.song.title} | {status} | {state.position:.1f} с")

        idx = state.line_index
        if idx is None:
            self._draw_text_with_shadow(cx, cy, "♪ ♪ ♪", self._font_main, "#CCCCCC")
            return

        if idx > 0:
            prev_text = " ".join(word.text for word in state.lines[idx - 1].words)
            self._draw_text_with_shadow(cx, cy - 60, prev_text, self._font_side, "#AAAAAA")

        self._draw_active_line(state.lines[idx], state.word_index, cx, cy)

        if idx + 1 < len(state.lines):
            next_text = " ".join(word.text for word in state.lines[idx + 1].words)
            self._draw_text_with_shadow(cx, cy + 60, next_text, self._font_side, "#CCCCCC")

    def _update_loop(self) -> None:
        state = self._player.get_state()
        self._render(state)
        self._root.after(50, self._update_loop)

    def _show_error(self, message: str) -> None:
        if self._debug:
            traceback.print_exc()
        messagebox.showerror("Ошибка", message)

    def _handle_tk_exception(self, _exc_type, exc_value, exc_tb) -> None:
        if self._debug:
            traceback.print_exception(_exc_type, exc_value, exc_tb)
        messagebox.showerror("Ошибка", str(exc_value))

    def _on_close(self) -> None:
        self._player.stop()
        self._root.destroy()

    def run(self) -> None:
        """Запускает главный цикл окна."""
        self._update_loop()
        self._root.mainloop()