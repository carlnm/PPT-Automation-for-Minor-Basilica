"""Audio capture and offline transcription."""
import threading
import time

import numpy as np

RATE = 16000


def load_model(cfg):
    from faster_whisper import WhisperModel
    return WhisperModel(cfg["model"], device=cfg["device"], compute_type=cfg["compute_type"],
                        local_files_only=True)


def transcribe(model, audio):
    # No initial_prompt on purpose: prompting with cue phrases can make Whisper invent them.
    segments, _ = model.transcribe(audio, language="en", beam_size=1, vad_filter=True,
                                   condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segments).strip()


class Listener(threading.Thread):
    def __init__(self, cfg, model, on_text, log=print):
        super().__init__(daemon=True)
        self.cfg, self.model, self.on_text, self.log = cfg, model, on_text, log
        self.size = int(cfg["window_seconds"] * RATE)
        self.buffer = np.zeros(0, dtype=np.float32)
        self.lock = threading.Lock()

    def clear(self):
        """Forget old audio so one spoken cue cannot fire twice."""
        with self.lock:
            self.buffer = np.zeros(0, dtype=np.float32)

    def _audio(self, data, frames, when, status):
        with self.lock:
            self.buffer = np.concatenate([self.buffer, data[:, 0].copy()])[-self.size:]

    def run(self):
        import sounddevice as sd
        try:
            with sd.InputStream(samplerate=RATE, channels=1, dtype="float32",
                                device=self.cfg["audio_device"], callback=self._audio):
                self.log("Listening")
                while True:
                    started = time.monotonic()
                    with self.lock:
                        audio = self.buffer.copy()
                    if len(audio) >= RATE:
                        text = transcribe(self.model, audio)
                        if text:
                            self.on_text(text, time.monotonic() - started)
                    time.sleep(max(0.05, self.cfg["step_seconds"] - (time.monotonic() - started)))
        except Exception as e:
            self.log(f"AUDIO STOPPED: {e}. Use manual control.")
