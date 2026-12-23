import json
import pathlib
import types

from pptx import Presentation

from app.wps_mac import WPSMac, read_tags


def deck(tmp_path):
    d = Presentation()
    for tag in ("greeting", "lift_hearts"):
        slide = d.slides.add_slide(d.slide_layouts[1])
        slide.notes_slide.notes_text_frame.text = f"[CUE:{tag}]"
    path = tmp_path / "d.pptx"
    d.save(path)
    return path


def test_tags_to_slide_numbers(tmp_path):
    assert read_tags(deck(tmp_path)) == {"greeting": 1, "lift_hearts": 2}


def test_sends_slide_number_and_skips_untagged(tmp_path):
    calls, logs = [], []

    def fake(args, **kw):
        calls.append(args)
        return types.SimpleNamespace(returncode=0, stderr="")

    wps = WPSMac(deck(tmp_path), log=logs.append, run=fake)
    wps.send("lift_hearts")
    wps.send("creed")
    assert [c[-3:] for c in calls] == [["wpsoffice", "2", "1"]]
    assert "creed" in logs[0]
