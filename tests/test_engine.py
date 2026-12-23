import pathlib

from app.engine import Engine, load_preset
from app.server import Controller, create_app

ROOT = pathlib.Path(__file__).resolve().parent.parent


def make(preset="sunday"):
    now = [0.0]
    e = Engine(load_preset(ROOT / "liturgy" / f"{preset}.json"), clock=lambda: now[0])
    return e, now


def at(e, state_id):
    return [s["id"] for s in e.states].index(state_id)


def test_every_cue_in_order():
    for preset in ("sunday", "weekday"):
        e, now = make(preset)
        for i, s in enumerate(e.states):
            if s["type"] == "spoken":
                now[0] += 30
                assert e.hear(s["cues"][0]) == i, (preset, s["id"])
                e.resume()


def test_overlapping_window_does_not_fire_twice():
    e, _ = make()
    e.jump(at(e, "reading1"))
    assert e.hear("The word of the Lord.") == at(e, "reading1_end")
    assert e.hear("The word of the Lord.") is None


def test_one_missed_cue_recovers():
    e, _ = make()
    e.jump(at(e, "preface_greet"))
    assert e.hear("Let us give thanks to the Lord our God") == at(e, "give_thanks")


def test_homily_lock_until_resume():
    e, _ = make()
    e.jump(at(e, "gospel_announce"))
    assert e.hear("The Gospel of the Lord") == at(e, "gospel_end")
    assert e.hear("I believe in one God") is None
    e.resume()
    assert e.hear("I believe in one God") == at(e, "creed")


def test_fragments_and_chatter_ignored():
    e, _ = make()
    for text in ("the", "Lord", "please silence your phones"):
        assert e.hear(text) is None


def test_dashboard_and_overlay(tmp_path):
    from fastapi.testclient import TestClient
    e, _ = make()
    ctl = Controller(e, log_dir=tmp_path)
    with TestClient(create_app(ctl)) as client:
        assert client.get("/").status_code == 200
        with client.websocket_connect("/ws") as ws:
            ws.receive_json()
            ws.send_json({"cmd": "jump", "index": at(e, "lift_hearts")})
            assert ws.receive_json()["overlay"] == "We lift them up to the Lord."
            ws.send_json({"cmd": "blank"})
            assert ws.receive_json()["overlay"] == ""
