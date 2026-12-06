"""Графический интерфейс караоке-плеера на Tkinter."""

from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
import tkinter.font as tkfont
import traceback

from PIL import Image, ImageTk

from karaoke.core.evaluator import evaluate_singing
from karaoke.core.exceptions import KaraokeError
from karaoke.core.models import Line, Song
from karaoke.core.player import AudioBackend, KaraokePlayer, PlayerState
from karaoke.core.recorder import MicrophoneRecorder, save_wav
from karaoke.core.sync_editor import SyncSession


class SyncEditorDialog:
    """Простое окно для разметки таймингов слов по нажатию Пробела."""

    def __init__(self, parent: tk.Tk, backend: AudioBackend, debug: bool = False) -> None:
        self._backend = backend
        self._debug = debug
        self._session: SyncSession | None = None
        self._audio_path: Path | None = None

        self._win = tk.Toplevel(parent)
        self._win.title("Разметка таймингов слов")
        self._win.geometry("560x440")
        self._win.protocol("WM_DELETE_WINDOW", self._on_close)

        top = tk.Frame(self._win)
        top.pack(fill=tk.X, padx=10, pady=8)
        tk.Button(top, text="1. Выбрать аудио (.mp3/.wav)", command=self._choose_audio).pack(side=tk.LEFT)
        self._audio_label = tk.Label(top, text="Файл не выбран", fg="gray")
        self._audio_label.pack(side=tk.LEFT, padx=8)

        tk.Label(self._win, text="2. Вставьте текст песни (по строкам):").pack(anchor="w", padx=10)
        self._text = tk.Text(self._win, height=10)
        self._text.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)

        self._prompt_var = tk.StringVar(value="Нажмите 'Начать' и жмите ПРОБЕЛ на каждом слове")
        tk.Label(self._win, textvariable=self._prompt_var, font=("Arial", 13, "bold"), fg="#0055aa").pack(
            pady=8
        )

        btns = tk.Frame(self._win)
        btns.pack(fill=tk.X, padx=10, pady=10)
        tk.Button(btns, text="3. Начать разметку", command=self._start).pack(side=tk.LEFT)
        self._mark_btn = tk.Button(btns, text="Отметить слово (Пробел)", command=self._mark, state=tk.DISABLED)
        self._mark_btn.pack(side=tk.LEFT, padx=6)
        self._save_btn = tk.Button(btns, text="4. Сохранить .lrc", command=self._save, state=tk.DISABLED)
        self._save_btn.pack(side=tk.RIGHT)

        self._win.bind("<space>", self._on_space)

    def _choose_audio(self) -> None:
        path = filedialog.askopenfilename(
            parent=self._win, filetypes=[("Audio", "*.mp3 *.wav *.ogg")]
        )
        if path:
            self._audio_path = Path(path)
            self._audio_label.config(text=self._audio_path.name, fg="black")

    def _start(self) -> None:
        if not self._audio_path:
            messagebox.showinfo("Подсказка", "Сначала выберите аудиофайл.", parent=self._win)
            return
        try:
            self._session = SyncSession(self._text.get("1.0", tk.END), self._backend)
            self._session.start(self._audio_path)
            self._text.config(state=tk.DISABLED)
            self._mark_btn.config(state=tk.NORMAL)
            self._save_btn.config(state=tk.NORMAL)
            self._win.focus_set()
            self._update_prompt()
        except KaraokeError as exc:
            if self._debug:
                traceback.print_exc()
            messagebox.showerror("Ошибка", str(exc), parent=self._win)

    def _on_space(self, _event: tk.Event) -> str | None:
        if self._session and not self._session.is_finished:
            self._mark()
            return "break"
        return None

    def _mark(self) -> None:
        if not self._session:
            return
        has_more = self._session.mark_word()
        self._update_prompt()
        if not has_more:
            self._mark_btn.config(state=tk.DISABLED)

    def _update_prompt(self) -> None:
        if not self._session:
            return
        cur = self._session.current_word()
        if cur is None:
            self._prompt_var.set("Все слова отмечены! Нажмите 'Сохранить .lrc'.")
        else:
            preview = " ".join(self._session.upcoming_words(4))
            self._prompt_var.set(f"Жмите ПРОБЕЛ на слове: [{cur}]   ({preview})")

    def _save(self) -> None:
        if not self._session:
            return
        try:
            lrc_text = self._session.export_lrc()
        except KaraokeError as exc:
            messagebox.showerror("Ошибка", str(exc), parent=self._win)
            return

        default_dir = self._audio_path.parent if self._audio_path else Path(".")
        out = filedialog.asksaveasfilename(
            parent=self._win,
            initialdir=default_dir,
            initialfile="lyrics.lrc",
            defaultextension=".lrc",
            filetypes=[("LRC files", "*.lrc")],
        )
        if out:
            Path(out).write_text(lrc_text, encoding="utf-8")
            messagebox.showinfo("Готово", f"Тайминги сохранены в {out}", parent=self._win)
            self._on_close()

    def _on_close(self) -> None:
        self._backend.stop()
        self._win.destroy()


class KaraokeGUI:
    """Главное окно караоке-плеера."""

    def __init__(
        self,
        songs: list[Song],
        player: KaraokePlayer,
        backend: AudioBackend,
        debug: bool = False,
    ) -> None:
        self._songs = songs
        self._player = player
        self._backend = backend
        self._debug = debug
        self._recorder = MicrophoneRecorder()
        self._recorded_song: Song | None = None
        self._recorded_lines: list[Line] = []

        self._bg_photo: ImageTk.PhotoImage | None = None
        self._bg_source: Image.Image | None = None
        self._current_bg_path: Path | None = None

        self._root = tk.Tk()
        self._root.title("Караоке-плеер")
        self._root.geometry("980x580")
        self._root.minsize(720, 440)
        self._root.report_callback_exception = self._handle_tk_exception

        self._font_main = tkfont.Font(family="Arial", size=24, weight="bold")
        self._font_side = tkfont.Font(family="Arial", size=15)

        self._build_layout()
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_layout(self) -> None:
        left = tk.Frame(self._root, width=240, bg="#1e1e1e")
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

        self._record_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            left,
            text="Записывать микрофон",
            variable=self._record_var,
            bg="#1e1e1e",
            fg="white",
            selectcolor="#2b2b2b",
            activebackground="#1e1e1e",
            activeforeground="white",
        ).pack(anchor="w", padx=8, pady=(0, 6))

        tk.Button(left, text="Играть выбранную", command=self._play_selected).pack(
            fill=tk.X, padx=8, pady=(0, 6)
        )
        tk.Button(left, text="Разметка таймингов", command=self._open_sync_editor).pack(
            fill=tk.X, padx=8, pady=(0, 10)
        )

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
        self._stop_recording_only()
        song = self._songs[selection[0]]
        try:
            self._player.load_and_play(song)
            if self._record_var.get():
                self._recorder.start()
                self._recorded_song = song
                self._recorded_lines = self._player.get_state().lines
        except KaraokeError as exc:
            self._player.stop()
            self._stop_recording_only()
            self._show_error(str(exc))

    def _toggle_pause(self) -> None:
        self._player.toggle_pause()

    def _stop(self) -> None:
        self._player.stop()
        self._finish_recording_and_evaluate()

    def _stop_recording_only(self) -> None:
        if self._recorder.is_recording:
            self._recorder.stop()
        self._recorded_song = None
        self._recorded_lines = []

    def _finish_recording_and_evaluate(self) -> None:
        if not self._recorder.is_recording or not self._recorded_song:
            return
        samples = self._recorder.stop()
        song = self._recorded_song
        lines = self._recorded_lines
        self._recorded_song = None
        self._recorded_lines = []

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = song.title.replace(" ", "_")
        out_path = Path("recordings") / f"{safe_name}_{stamp}.wav"
        try:
            save_wav(out_path, samples, self._recorder.sample_rate)
            score = evaluate_singing(samples, self._recorder.sample_rate, lines)
            messagebox.showinfo(
                "Результат пения",
                f"Запись сохранена: {out_path}\n\n"
                f"Итоговая оценка: {score.total} / 100\n"
                f"Попадание в ритм: {score.rhythm_score} / 100\n"
                f"Точность нот: {score.pitch_score} / 100\n\n"
                f"{score.comment}",
            )
        except KaraokeError as exc:
            self._show_error(str(exc))

    def _open_sync_editor(self) -> None:
        self._stop()
        SyncEditorDialog(self._root, self._backend, debug=self._debug)

    def _load_background(self, path: Path | None) -> None:
        self._current_bg_path = path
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
                color = "#FFD700"
            elif word_index is not None and j < word_index:
                color = "#7CFC00"
            else:
                color = "#FFFFFF"

            self._draw_text_with_shadow(x, y, word.text, self._font_main, color, anchor="w")
            x += self._font_main.measure(word.text + " ")

    def _render(self, state: PlayerState) -> None:
        if state.background_path != self._current_bg_path:
            self._load_background(state.background_path)

        self._canvas.delete("all")
        w = self._canvas.winfo_width()
        h = self._canvas.winfo_height()
        cx, cy = w / 2, h / 2

        if self._bg_photo:
            self._canvas.create_image(0, 0, image=self._bg_photo, anchor="nw")

        if not state.song:
            self._draw_text_with_shadow(cx, cy, "Выберите песню слева", self._font_main, "white")
            return

        rec_tag = " | [REC]" if self._recorder.is_recording else ""
        status = "Пауза" if state.is_paused else "Играет"
        self._status_var.set(f"{state.song.title} | {status}{rec_tag} | {state.position:.1f} с")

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
        if state.is_finished:
            self._player.stop()
            self._finish_recording_and_evaluate()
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
        self._stop_recording_only()
        self._player.stop()
        self._root.destroy()

    def run(self) -> None:
        """Запускает главный цикл окна."""
        self._update_loop()
        self._root.mainloop()