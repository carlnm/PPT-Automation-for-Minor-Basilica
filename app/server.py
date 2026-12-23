"""Local dashboard and OBS overlay. Bound to 127.0.0.1 only."""
import asyncio
import csv
import datetime as dt
import pathlib
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Controller:
    def __init__(self, engine, ppt=None, shadow=False, log_dir=ROOT / "logs"):
        self.engine, self.ppt, self.shadow = engine, ppt, shadow
        self.listener = None
        self.clients, self.loop = set(), None
        self.heard, self.message, self.blank = "", "", False
        log_dir = pathlib.Path(log_dir)
        log_dir.mkdir(exist_ok=True)
        self.logfile = log_dir / f"session-{dt.datetime.now():%Y%m%d-%H%M%S}.csv"
        self.record("time", "event", "state", "detail")

    def record(self, *row):
        with open(self.logfile, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(row)

    def event(self, kind, detail=""):
        i = self.engine.index
        state = self.engine.states[i]["id"] if i >= 0 else ""
        self.record(dt.datetime.now().isoformat(timespec="milliseconds"), kind, state, detail)

    def state(self):
        s = self.engine.snapshot()
        hide = self.blank or self.shadow
        s.update(heard=self.heard, message=self.message, shadow=self.shadow,
                 overlay="" if hide else s["lower_third"],
                 states=[x["label"] for x in self.engine.states])
        return s

    def publish(self):
        """Safe to call from any thread."""
        if self.loop and not self.loop.is_closed():
            asyncio.run_coroutine_threadsafe(self._send(), self.loop)

    async def _send(self):
        data = self.state()
        for ws in list(self.clients):
            try:
                await ws.send_json(data)
            except Exception:
                self.clients.discard(ws)

    def log(self, message):
        print(message)
        self.message = message
        self.event("system", message)
        self.publish()

    def show(self, i):
        self.blank = False
        if self.ppt and not self.shadow:
            self.ppt.goto(self.engine.states[i]["id"])

    def on_text(self, text, seconds=0.0):
        self.heard = text
        i = self.engine.hear(text)
        if i is not None:
            self.show(i)
            if self.listener:
                self.listener.clear()
            self.event("auto", f"{seconds:.2f}s | {text}")
        self.publish()

    def command(self, msg):
        cmd, e = msg.get("cmd"), self.engine
        i = None
        if cmd == "next":
            i = e.next()
        elif cmd == "prev":
            i = e.prev()
        elif cmd == "jump":
            i = e.jump(int(msg.get("index", -1)))
        elif cmd == "toggle":
            e.auto = not e.auto
        elif cmd == "resume":
            e.resume()
        elif cmd == "blank":
            self.blank = not self.blank
        elif cmd == "test":
            return self.on_text(str(msg.get("text", "")))
        if i is not None:
            self.show(i)
        if self.listener:
            self.listener.clear()
        self.event("operator", cmd)
        self.publish()


def local(origin):
    return origin is None or urlparse(origin).hostname in ("127.0.0.1", "localhost")


def create_app(ctl):
    @asynccontextmanager
    async def lifespan(app):
        ctl.loop = asyncio.get_running_loop()
        if ctl.listener:
            ctl.listener.start()
        yield

    app = FastAPI(lifespan=lifespan)

    @app.get("/")
    def dashboard():
        return FileResponse(ROOT / "static" / "dashboard.html")

    @app.get("/overlay")
    def overlay():
        return FileResponse(ROOT / "static" / "overlay.html")

    @app.websocket("/ws")
    async def ws(sock: WebSocket):
        # Stops other websites open in a browser from controlling the slides.
        if not local(sock.headers.get("origin")):
            await sock.close(code=1008)
            return
        await sock.accept()
        ctl.clients.add(sock)
        await sock.send_json(ctl.state())
        try:
            while True:
                ctl.command(await sock.receive_json())
        except WebSocketDisconnect:
            pass
        finally:
            ctl.clients.discard(sock)

    return app
