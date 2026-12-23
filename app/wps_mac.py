"""WPS Presentation on macOS.

WPS is driven the same way a person would: bring it to the front, type the slide
number, press Return. Slide numbers come from [CUE:...] tags in the notes of the
saved .pptx file. Needs Accessibility permission for the app running Python.
"""
import pathlib
import queue
import subprocess
import threading
import time

from pptx import Presentation

from app.ppt import TAG

# argv: WPS app name, slide number, "1" to give focus back afterwards
SCRIPT = '''
on run argv
    set wpsName to item 1 of argv
    if application wpsName is not running then error "WPS is not running"
    tell application "System Events" to set previous to name of first application process whose frontmost is true
    -- only wait when WPS actually has to be brought forward
    ignoring case
        set alreadyFront to previous contains "wps"
    end ignoring
    if not alreadyFront then
        tell application wpsName to activate
        delay 0.35
    end if
    tell application "System Events"
        set nowFront to name of first application process whose frontmost is true
        ignoring case
            if nowFront does not contain "wps" then error "WPS did not come to the front, nothing typed"
        end ignoring
        -- physical key codes for the digits 0-9, one press at a time
        set digitKeys to {29, 18, 19, 20, 21, 23, 22, 26, 28, 25}
        repeat with d in characters of (item 2 of argv)
            key code (item ((d as integer) + 1) of digitKeys)
            delay 0.05
        end repeat
        delay 0.1
        key code 36
    end tell
    if item 3 of argv is "1" and not alreadyFront then
        delay 0.2
        tell application "System Events" to set frontmost of process previous to true
    end if
end run
'''


def read_tags(path):
    tags = {}
    for number, slide in enumerate(Presentation(str(path)).slides, start=1):
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            for name in TAG.findall(slide.notes_slide.notes_text_frame.text):
                tags.setdefault(name, number)
    return tags


class WPSMac:
    def __init__(self, deck, app_name="wpsoffice", return_focus=True, log=print,
                 run=subprocess.run):
        self.deck = pathlib.Path(deck).expanduser()
        self.app_name, self.return_focus = app_name, return_focus
        self.log, self.run = log, run
        self.jobs = queue.Queue()
        self._tags, self._stamp = {}, None
        threading.Thread(target=self._work, daemon=True).start()

    def goto(self, state_id):
        self.jobs.put(state_id)

    def tags(self):
        """Re-read the deck only after it has been saved again."""
        stamp = self.deck.stat().st_mtime_ns
        if stamp != self._stamp:
            self._tags, self._stamp = read_tags(self.deck), stamp
        return self._tags

    def send(self, state_id):
        slide = self.tags().get(state_id)
        if slide is None:
            self.log(f"WPS: no slide tagged [CUE:{state_id}] in {self.deck.name}, not moving")
            return
        started = time.monotonic()
        result = self.run(["osascript", "-e", SCRIPT, self.app_name, str(slide),
                           "1" if self.return_focus else "0"],
                          capture_output=True, text=True, timeout=10)
        if result.returncode:
            self.log(f"WPS error: {result.stderr.strip()}")
        else:
            print(f"WPS: slide {slide} sent in {time.monotonic() - started:.2f}s")

    def _work(self):
        while True:
            state_id = self.jobs.get()
            try:
                self.send(state_id)
            except Exception as e:  # never let WPS stop the controller
                self.log(f"WPS error: {e}")