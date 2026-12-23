"""Run once while online. After this the system works offline."""
import json
import pathlib

from faster_whisper import WhisperModel

cfg = json.loads(pathlib.Path(__file__).with_name("config.json").read_text())
WhisperModel(cfg["model"], device="cpu", compute_type="int8")
print("Model", cfg["model"], "is ready for offline use.")
