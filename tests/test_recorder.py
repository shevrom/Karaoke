from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
from karaoke.core.exceptions import AudioError
from karaoke.core.recorder import MicrophoneRecorder, save_wav


class FakeStream:
    def __init__(self, samplerate: int, channels: int, dtype: str, callback) -> None:
        self.callback = callback

    def start(self) -> None:
        self.callback(np.array([[100], [200], [-100]], dtype=np.int16), 3, None, None)

    def stop(self) -> None: ...
    def close(self) -> None: ...


def test_save_wav(tmp_path: Path) -> None:
    out = tmp_path / "sub" / "rec.wav"
    samples = np.array([10, -20, 30, -40], dtype=np.int16)
    save_wav(out, samples, sample_rate=16000)

    data, sr = sf.read(str(out), dtype="int16")
    assert sr == 16000
    assert list(data) == [10, -20, 30, -40]


def test_recorder_with_fake_stream() -> None:
    rec = MicrophoneRecorder(sample_rate=16000, stream_factory=FakeStream)
    assert rec.stop().size == 0

    rec.start()
    assert rec.is_recording is True
    rec.start()

    data = rec.stop()
    assert rec.is_recording is False
    assert list(data) == [100, 200, -100]


def test_recorder_error() -> None:
    def broken_factory(**_kwargs):
        raise RuntimeError("No mic")

    rec = MicrophoneRecorder(stream_factory=broken_factory)
    with pytest.raises(AudioError):
        rec.start()