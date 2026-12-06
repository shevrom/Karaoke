"""Запись звука с микрофона и сохранение."""

import threading
from pathlib import Path
from typing import Any, Callable

import numpy as np
import soundfile as sf

from .exceptions import AudioError


def save_wav(path: Path, samples: np.ndarray, sample_rate: int = 44100) -> Path:
    """Сохраняет аудиоданные в WAV-файл."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.asarray(samples, dtype=np.int16).flatten()
    try:
        sf.write(str(path), pcm, sample_rate)
    except Exception as exc:
        raise AudioError(f"Не удалось сохранить запись '{path}': {exc}") from exc
    return path


class MicrophoneRecorder:
    """Записывает аудио с микрофона в память."""

    def __init__(
        self,
        sample_rate: int = 44100,
        stream_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.sample_rate = sample_rate
        self._stream_factory = stream_factory
        self._chunks: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._stream: Any = None
        self.is_recording = False

    def _audio_callback(self, indata: np.ndarray, _frames: int, _time: Any, _status: Any) -> None:
        with self._lock:
            self._chunks.append(indata.copy())

    def start(self) -> None:
        """Запускает запись с микрофона."""
        if self.is_recording:
            return
        self._chunks.clear()
        factory = self._stream_factory
        if factory is None:
            import sounddevice as sd
            factory = sd.InputStream

        try:
            self._stream = factory(
                samplerate=self.sample_rate,
                channels=1,
                dtype="int16",
                callback=self._audio_callback,
            )
            self._stream.start()
            self.is_recording = True
        except Exception as exc:
            self._stream = None
            raise AudioError(f"Не удалось включить микрофон: {exc}") from exc

    def stop(self) -> np.ndarray:
        """Останавливает запись и возвращает массив int16-сэмплов."""
        if not self.is_recording:
            return np.array([], dtype=np.int16)

        try:
            if self._stream is not None:
                self._stream.stop()
                self._stream.close()
        finally:
            self._stream = None
            self.is_recording = False

        with self._lock:
            if not self._chunks:
                return np.array([], dtype=np.int16)
            return np.concatenate(self._chunks, axis=0).flatten().astype(np.int16)