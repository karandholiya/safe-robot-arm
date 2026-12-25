"""Opens the page in a real browser, without a window. A mistake in the page's own code shows up here."""

import contextlib
import json
import logging
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import pytest
from websockets.sync.client import connect
from werkzeug.serving import make_server

from safe_arm.app import System, create_app
from safe_arm.llm import Parser

NAMES = "msedge", "google-chrome", "chromium", "chrome"
FOLDERS = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
FILES = "Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"
FOUND = [shutil.which(n) for n in NAMES] + [
    str(Path(d, f)) for d in FOLDERS if d for f in FILES if Path(d, f).exists()
]
BROWSER = next(filter(None, FOUND), None)
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not BROWSER, reason="no Edge or Chrome on this computer"),
]


@contextlib.contextmanager
def opened(url: str, width: int, height: int):
    """A browser without a window, with our page in it."""
    options = ["--headless=new", "--remote-debugging-port=0", "--no-first-run", "--mute-audio"]
    options += ["--enable-unsafe-swiftshader"] + ["--no-sandbox"] * ("CI" in os.environ)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        browser = subprocess.Popen(
            [BROWSER, *options, f"--user-data-dir={folder}", "about:blank"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            note = Path(folder, "DevToolsActivePort")
            for _ in range(300):
                if note.exists() and note.read_text().strip():
                    break
                time.sleep(0.1)
            with urllib.request.urlopen(
                f"http://127.0.0.1:{note.read_text().split()[0]}/json"
            ) as r:
                tab = next(t for t in json.load(r) if t["type"] == "page")
            with connect(tab["webSocketDebuggerUrl"], max_size=None) as line:
                page = Page(line)
                for part in ("Runtime", "Log", "Page"):
                    page.ask(f"{part}.enable")
                size = dict(width=width, height=height, deviceScaleFactor=1, mobile=width < 700)
                page.ask("Emulation.setDeviceMetricsOverride", **size)
                page.ask("Page.navigate", url=url)
                yield page
        finally:
            browser.kill()
            browser.wait(20)


class Page:
    """Talks to the browser over its debugging line, and remembers every mistake it reports."""

    def __init__(self, line) -> None:
        self.line, self.errors, self.n = line, [], 0

    def ask(self, method: str, **params) -> dict:
        self.n += 1
        self.line.send(json.dumps(dict(id=self.n, method=method, params=params)))
        while True:
            m = json.loads(self.line.recv(timeout=90))
            if m.get("id") == self.n:
                return m.get("result", {})
            self.hear(m.get("method"), m.get("params", {}))

    def hear(self, what: str, p: dict) -> None:
        if what == "Runtime.consoleAPICalled" and p["type"] == "error":
            self.errors.append([a.get("description") or a.get("value") for a in p["args"]])
        elif what == "Runtime.exceptionThrown":
            self.errors.append(p["exceptionDetails"])
        elif what == "Log.entryAdded" and p["entry"]["level"] == "error":
            self.errors.append(p["entry"]["text"])

    def do(self, code: str):
        got = self.ask("Runtime.evaluate", expression=code, returnByValue=True)
        assert "exceptionDetails" not in got, got
        return got["result"].get("value")

    def until(self, code: str, seconds: float = 30) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            if self.do(code):
                return True
            time.sleep(0.1)
        return False


@pytest.fixture(scope="module")
def robot():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    system = System(Parser(None))
    system.palm.start = system.voice.start = lambda: None  # no camera and no microphone in a test
    system.start()
    server = make_server("127.0.0.1", port, create_app(system, port), threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield system, f"http://127.0.0.1:{port}/"
    server.shutdown()
    system.close()


# The "?" matters on a busy computer, where the browser may not have read the page yet
OPEN = "document.getElementById('loading')?.hidden && document.getElementById('now').dataset.s"


def test_a_command_a_stop_and_the_way_back(robot):
    system, url = robot
    system.load("theatre")
    with opened(url, 1300, 800) as page:
        assert page.until(f"({OPEN}) === 'ready'", 90)
        assert page.do("document.getElementById('eye').hidden") is False
        assert page.do("document.getElementById('eyeName').textContent") == "Arm camera"
        page.do("document.querySelector('#chips button').click()")
        assert page.until(f"({OPEN}) === 'busy'")
        assert page.do("document.getElementById('kind').className") == "execute"
        page.do("document.getElementById('stop').click()")
        assert page.until("!document.getElementById('halt').hidden") and system.latch.is_set()
        page.do("document.getElementById('resume').onpointerdown()")  # held for a second
        assert page.until(f"({OPEN}) === 'ready'") and not system.latch.is_set()
        for control in ("mouse", "off"):
            page.do(f"document.querySelector('[data-m={control}]').click()")
            assert page.until(
                f"document.querySelector('[data-m={control}]').ariaSelected === 'true'"
            )
        page.do("document.getElementById('whyBtn').click()")
        assert page.until("document.querySelector('#gap svg path') !== null")
        assert not page.errors, page.errors


def test_every_scene_fits_on_a_phone_in_every_language(robot):
    system, url = robot
    # Everything that can be pressed is inside the window, and the robot is not hidden behind the goals.
    outside = """[...document.querySelectorAll('#tools > *, #mission, #dock, #demo, #stop, #whyBtn')]
        .filter(e => e.offsetWidth).map(e => [e.id, e.getBoundingClientRect()])
        .filter(([, r]) => r.left < 0 || r.right > innerWidth || r.top < 0 || r.bottom > innerHeight)
        .map(([id]) => id).join()"""
    with opened(url, 390, 844) as page:
        assert page.until(f"({OPEN}) === 'ready'", 90)
        for scene, lang in (("cafe", "es"), ("cave", "hi"), ("music", "fr")):
            page.do(f"document.getElementById('lang').value = '{lang}'")
            page.do(
                "document.getElementById('lang').onchange({target: document.getElementById('lang')})"
            )
            tab = f"[...document.querySelectorAll('#worlds button')].find(b => b.title === {json.dumps(title(scene, lang))})"
            assert page.until(f"!!{tab}")
            page.do(f"{tab}.click()")
            assert page.until(f"{tab}?.ariaCurrent === 'true' && ({OPEN}) === 'ready'", 60)
            time.sleep(0.5)
            assert page.do(outside) == "", (scene, lang)
            assert "undefined" not in page.do("document.body.innerText")
        assert not page.errors, page.errors


def title(scene: str, lang: str) -> str:
    from safe_arm.languages import text_of
    from safe_arm.worlds import WORLDS

    return text_of(WORLDS[scene].title, lang)
