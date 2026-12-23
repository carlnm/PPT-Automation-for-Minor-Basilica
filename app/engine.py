"""Liturgy state machine. No audio, PowerPoint or network code, so it is easy to test."""
import json
import re
import threading
import time

from rapidfuzz import fuzz


def normalize(text):
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split())


def score(cue, heard):
    # A short fragment must not count as the whole cue.
    if len(heard) < 0.85 * len(cue):
        return 0.0
    return fuzz.partial_ratio(cue, heard)


def load_preset(path):
    with open(path, encoding="utf-8") as f:
        states = json.load(f)
    ids = [s["id"] for s in states]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate state id in " + str(path))
    return states


class Engine:
    def __init__(self, states, threshold=82, lookahead=2, cooldown=6.0, clock=time.monotonic):
        self.states = states
        self.threshold = threshold
        self.lookahead = lookahead
        self.cooldown = cooldown
        self.clock = clock
        self.index = -1          # nothing shown yet
        self.auto = True
        self.locked = False      # homily lock
        self._recent = {}        # cue -> time it last fired
        self._lock = threading.RLock()

    def candidates(self):
        """The next few SPOKEN states. Manual ones (hymns) never block the way."""
        found = []
        for i in range(self.index + 1, len(self.states)):
            if self.states[i]["type"] == "spoken":
                found.append(i)
                if len(found) > self.lookahead:
                    break
        return found

    def hear(self, transcript):
        """Return the new state index if the transcript triggers one, else None."""
        with self._lock:
            if not self.auto or self.locked:
                return None
            heard, now, best = normalize(transcript), self.clock(), None
            for i in self.candidates():
                for cue in map(normalize, self.states[i]["cues"]):
                    if now - self._recent.get(cue, -1e9) < self.cooldown:
                        continue
                    sc = score(cue, heard)
                    if sc < self.threshold:
                        continue
                    # Best score, then the more specific cue, then the nearest state.
                    key = (round(sc / 5), len(cue), -i)
                    if best is None or key > best[0]:
                        best = (key, i, cue)
            if best is None:
                return None
            _, i, cue = best
            self._recent[cue] = now
            self._move(i)
            return i

    def _move(self, i):
        self.index = i
        self.locked = bool(self.states[i].get("lock_after"))

    # Operator actions: each one re-syncs the state machine.
    def jump(self, i):
        with self._lock:
            if 0 <= i < len(self.states):
                self._move(i)
                self._recent.clear()
                return i
            return None

    def next(self):
        return self.jump(self.index + 1)

    def prev(self):
        return self.jump(self.index - 1)

    def resume(self):
        with self._lock:
            self.locked = False
            self.auto = True

    def snapshot(self):
        with self._lock:
            cur = self.states[self.index] if self.index >= 0 else None
            return {
                "index": self.index,
                "auto": self.auto,
                "locked": self.locked,
                "current": cur["label"] if cur else "(not started)",
                "lower_third": cur["lower_third"] if cur else "",
                "waiting_for": [self.states[i]["label"] for i in self.candidates()],
            }
