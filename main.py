import argparse
import json
import os
import pathlib
import sys

import uvicorn

from app.engine import Engine, load_preset
from app.server import Controller, create_app

ROOT = pathlib.Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser(description="Automated Mass slides and livestream overlay")
    ap.add_argument("--preset", help="e.g. liturgy/weekday.json")
    ap.add_argument("--shadow", action="store_true", help="listen and log only, no output")
    ap.add_argument("--no-audio", action="store_true", help="test from the dashboard by typing")
    ap.add_argument("--no-ppt", "--no-slides", action="store_true")
    ap.add_argument("--devices", action="store_true", help="list audio inputs and exit")
    ap.add_argument("--deck", help="Mac/WPS: the .pptx you are presenting")
    ap.add_argument("--check", action="store_true", help="Mac/WPS: list tagged slides and exit")
    ap.add_argument("--goto", metavar="ID", help="Mac/WPS: jump once to a tagged slide and exit")
    args = ap.parse_args()

    if args.devices:
        import sounddevice
        print(sounddevice.query_devices())
        return
    os.chdir(ROOT)
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    deck = args.deck or cfg["deck"]
    if args.check or args.goto:
        from app.wps_mac import WPSMac, read_tags
        if args.goto:
            WPSMac(deck, cfg["wps_app_name"], cfg["return_focus"]).send(args.goto)
            return
        tags = read_tags(pathlib.Path(deck).expanduser())
        for s in load_preset(args.preset or cfg["preset"]):
            print(f"{s['id']:18} {('slide ' + str(tags[s['id']])) if s['id'] in tags else '-- no tag --'}")
        return
    engine = Engine(load_preset(args.preset or cfg["preset"]), cfg["threshold"],
                    cfg["lookahead"], cfg["cooldown_seconds"])
    ppt = None
    ctl = Controller(engine, shadow=args.shadow)
    if not args.no_ppt and sys.platform == "win32":
        from app.ppt import PowerPoint
        ppt = ctl.ppt = PowerPoint(ctl.log)
    elif not args.no_ppt and sys.platform == "darwin":
        from app.wps_mac import WPSMac
        ppt = ctl.ppt = WPSMac(deck, cfg["wps_app_name"], cfg["return_focus"], ctl.log)
    if not args.no_audio:
        from app.stt import Listener, load_model
        ctl.listener = Listener(cfg, load_model(cfg), ctl.on_text, ctl.log)
    print(f"Dashboard: http://127.0.0.1:{cfg['port']}/")
    print(f"OBS Browser Source: http://127.0.0.1:{cfg['port']}/overlay")
    uvicorn.run(create_app(ctl), host="127.0.0.1", port=cfg["port"], log_level="warning")


if __name__ == "__main__":
    main()
