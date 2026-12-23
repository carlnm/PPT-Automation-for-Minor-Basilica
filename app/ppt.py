"""PowerPoint control. Each state maps to a slide by a tag in the slide's NOTES,
for example [CUE:greeting], so adding or moving slides does not break anything."""
import queue
import re
import threading

TAG = re.compile(r"\[CUE:\s*([A-Za-z0-9_]+)\s*\]")


def read_tags(presentation):
    tags = {}
    for slide in presentation.Slides:
        if not slide.HasNotesPage:
            continue
        for shape in slide.NotesPage.Shapes:
            if shape.HasTextFrame:
                for name in TAG.findall(shape.TextFrame.TextRange.Text):
                    tags.setdefault(name, slide.SlideIndex)
    return tags


class PowerPoint:
    """All COM calls run on one thread, as COM requires."""

    def __init__(self, log=print):
        self.log = log
        self.jobs = queue.Queue()
        threading.Thread(target=self._run, daemon=True).start()

    def goto(self, state_id):
        self.jobs.put(state_id)

    def _run(self):
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        while True:
            state_id = self.jobs.get()
            try:
                app = win32com.client.GetActiveObject("PowerPoint.Application")
                if app.SlideShowWindows.Count == 0:
                    self.log("PowerPoint: start the slide show (F5) first")
                    continue
                window = app.SlideShowWindows(1)
                slide = read_tags(window.Presentation).get(state_id)
                if slide is None:
                    self.log(f"PowerPoint: no slide tagged [CUE:{state_id}], not moving")
                    continue
                window.View.GotoSlide(slide)
            except Exception as e:  # never let PowerPoint stop the controller
                self.log(f"PowerPoint error: {e}")
