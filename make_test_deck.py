"""Creates test_deck.pptx: one tagged slide per state, to try PowerPoint control."""
import json
import sys

from pptx import Presentation

states = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "liturgy/sunday.json", encoding="utf-8"))
deck = Presentation()
for s in states:
    slide = deck.slides.add_slide(deck.slide_layouts[1])
    slide.shapes.title.text = s["label"]
    slide.placeholders[1].text = s["lower_third"]
    slide.notes_slide.notes_text_frame.text = f"[CUE:{s['id']}]"
deck.save("test_deck.pptx")
print("Saved test_deck.pptx")
