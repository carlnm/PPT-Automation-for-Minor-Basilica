"""Phase 1: replay a recorded Mass through the same windows the live system uses.

    python benchmark.py recording.wav [liturgy/sunday.json]
"""
import json
import pathlib
import sys
import time

from faster_whisper.audio import decode_audio

from app.engine import Engine, load_preset
from app.stt import RATE, load_model, transcribe

cfg = json.loads(pathlib.Path(__file__).with_name("config.json").read_text())
audio = decode_audio(sys.argv[1], sampling_rate=RATE)
now = [0.0]
engine = Engine(load_preset(sys.argv[2] if len(sys.argv) > 2 else cfg["preset"]),
                cfg["threshold"], cfg["lookahead"], cfg["cooldown_seconds"], clock=lambda: now[0])
model = load_model(cfg)
size, step = int(cfg["window_seconds"] * RATE), int(cfg["step_seconds"] * RATE)
costs, cleared = [], 0
for end in range(step, len(audio) + 1, step):
    now[0] = end / RATE
    start = time.perf_counter()
    text = transcribe(model, audio[max(cleared, end - size):end])
    costs.append(time.perf_counter() - start)
    i = engine.hear(text) if text else None
    if i is not None:
        cleared = end
        m, s = divmod(int(now[0]), 60)
        print(f"{m:02}:{s:02}  {engine.states[i]['label']:35} <- {text}")
    if engine.locked:
        engine.resume()  # there is no operator during a benchmark

costs.sort()
if costs:
    print(f"\nSeconds per window: median {costs[len(costs)//2]:.2f}, "
          f"95th percentile {costs[int(len(costs)*.95)]:.2f} (must stay below {cfg['step_seconds']})")
