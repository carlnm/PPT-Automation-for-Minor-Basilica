# Mass Slide & Livestream Overlay (Mac + WPS)

## Setup (macOS, WPS Office, Python 3.10+)

    cd mass-slides
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    python download_model.py          (once, needs internet)

## Permissions (System Settings > Privacy & Security)

Allow the app you run Python from (usually Terminal) under **Accessibility** and
**Microphone**. When macOS asks to let it control System Events or WPS, click OK.

## Test WPS first

    python make_test_deck.py
    open test_deck.pptx in WPS and start the slide show
    python main.py --check
    python main.py --goto lift_hearts

The show should jump to that slide. If WPS does not come forward, check the app's
name in your Applications folder and put it in `wps_app_name` in `config.json`.

## Try it without a soundboard

    python main.py --no-audio

Open http://127.0.0.1:8765/ and type a cue such as `lift up your hearts`.
The system only listens for the next few cues, so first click the part just before it.

## Prepare the real deck

In each slide's **Notes**, add the tag for its part, e.g. `[CUE:greeting]`, save as
`.pptx`, and put its full path in `deck` in `config.json` (or use `--deck`).
Start the slide show before the controller sends anything: in editing view the
typed number would go into the deck.

## OBS

Add a Browser Source with URL `http://127.0.0.1:8765/overlay`, size 1920 x 1080.

## Run

    python main.py --devices                        find your line-in number
    (put it in config.json as "audio_device")
    python main.py                                  Sunday
    python main.py --preset liturgy/weekday.json    Weekday
    python main.py --shadow                         listen and log only

Logs for your success metrics are saved in `logs/`. Delete them and any recordings as your privacy rule says.

## Phase 1 benchmark

    python benchmark.py recorded_mass.wav

## Before live use

- Check every cue and response in `liturgy/*.json` against the Missal your parish uses,
  with your liturgy reviewer. Long texts show only a title; paste approved text into `lower_third`.
- Sung parts and hymns are manual (Next / Prev / click a part).
- WPS comes to the front for a moment on every change. Do not type in other apps during Mass.
- The clicker moves the slides only. The controller does not notice clicker presses,
  so use the dashboard while it is running.
- If it crashes: use the clicker. The overlay should clear itself; if not, hide the OBS source.

## Tests

    python -m pytest

## Windows

The same code still drives desktop PowerPoint on Windows (`venv\Scripts\activate`).
