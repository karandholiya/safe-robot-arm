import ast
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from safe_arm import config as C
from safe_arm import voice
from safe_arm.languages import LANGS, say
from safe_arm.llm import Parser
from safe_arm.stop import StopLatch
from safe_arm.system import System
from safe_arm.voice import BLOCK, RATE, WHISPER, Listener, Transcriber


def listen(final, seconds=1.0, while_talking=""):
    """Feeds silence, a tone, then silence, with a fake speech model."""
    latch, heard = StopLatch(), []
    ear = Listener(latch, lambda t: heard.append((t, latch.is_set())))
    ear.transcribe = lambda audio, quick=False: while_talking if quick else final
    tone = 0.1 * np.sin(np.arange(int(seconds * RATE)) * 0.2)
    sound = np.concatenate([np.zeros(RATE // 2), tone, np.zeros(RATE)]).astype(np.float32)
    for i in range(0, len(sound) - BLOCK, BLOCK):
        ear.feed(sound[i : i + BLOCK])
    return latch, heard


def test_command_is_passed_on():
    latch, heard = listen("go home", 0.4)
    assert heard == [("go home", False)] and not latch.is_set()


def test_stop_sets_the_latch_before_anything_else_sees_the_text():
    _, heard = listen("stop", 0.4)
    assert heard == [("stop", True)]


def test_stop_is_caught_while_still_talking():
    latch, heard = listen("something else", 2.0, while_talking="well then stop")
    assert latch.is_set() and latch.info.source == "voice"


def test_silence_does_nothing():
    latch, heard = listen("made-up words", 0.0)
    assert not heard and not latch.is_set()


def test_voice_code_is_independent_of_the_language_model():
    tree = ast.parse((Path(C.ROOT) / "safe_arm" / "voice.py").read_text("utf-8"))
    used = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not used & {"llm", "rules", "safety", "pipeline"}


@pytest.mark.model
@pytest.mark.skipif(not (WHISPER / "model.bin").exists(), reason="speech model not downloaded")
def test_real_whisper_hears_nothing_in_silence():
    assert Transcriber()(np.zeros(RATE, np.float32)) == ""


# ---- the microphone itself, imitated ----
class Microphone:
    """Stands in for the sounddevice package. Sends silence until it is unplugged."""

    def __init__(self):
        self.plugged, self.open, self.InputStream = True, 0, self._stream
        self.closes = threading.Event()  # a dead one can hang while it is closed
        self.closes.set()

    def _stream(self, callback, blocksize, **_):
        self.callback, self.blocksize = callback, blocksize
        return self

    def __enter__(self):
        self.open += 1
        over = threading.Event()
        self.ends = getattr(self, "ends", []) + [over]
        send = self.callback

        def run():
            while not over.wait(0.01):
                if self.plugged:
                    send(np.zeros((self.blocksize, 1), np.float32))

        threading.Thread(target=run, daemon=True).start()

    def __exit__(self, *_):
        self.closes.wait(20)
        self.open -= 1
        self.ends.pop(0).set()


def until(true, seconds=8.0):
    end = time.monotonic() + seconds
    while not true() and time.monotonic() < end:
        time.sleep(0.01)
    return true()


@pytest.fixture
def mic(monkeypatch):
    m = Microphone()
    monkeypatch.setitem(sys.modules, "sounddevice", m)
    return m


def test_a_lost_microphone_is_noticed(mic, monkeypatch):
    monkeypatch.setattr(voice, "GONE", 0.5)
    faults = []
    ear = Listener(StopLatch(), None, lambda lang: lambda *_: "")
    ear.on_fault = lambda: faults.append(ear.status)
    ear.start()
    assert until(lambda: ear.status == "listening")
    time.sleep(1.0)
    assert ear.status == "listening"  # silence alone is no fault
    mic.plugged = False
    mic.closes.clear()
    assert until(lambda: faults) and "stopped sending sound" in faults[0]
    mic.closes.set()
    assert until(lambda: mic.open == 0) and ear.status == faults[0]
    # It can be switched on again
    mic.plugged = True
    ear.start()
    assert until(lambda: ear.status == "listening")
    ear.stop()


def test_a_quick_off_and_on_leaves_one_listener(mic):
    ear = Listener(StopLatch(), None, lambda lang: lambda *_: "")
    ear.start()
    assert until(lambda: ear.status == "listening")
    ear.stop()
    ear.start()
    assert until(lambda: ear.status == "listening")
    assert until(lambda: mic.open == 1)
    ear.stop()
    assert until(lambda: mic.open == 0) and ear.status == "off"


def test_switched_off_while_the_model_loads(mic):
    go, made = threading.Event(), []

    def slow(lang):
        made.append(lang)
        go.wait(8)
        return lambda *_: ""

    ear = Listener(StopLatch(), None, slow)
    ear.start()
    assert until(lambda: made)
    first = next(t for t in threading.enumerate() if t.name == "voice")
    ear.stop()
    go.set()
    first.join(8)
    assert not first.is_alive() and ear.status == "off" and mic.open == 0


def test_the_robot_says_that_it_cannot_hear():
    s = System(Parser(None))
    s.voice.on_fault()
    line = s.chat[-1]["parts"]
    assert "I cannot hear you say stop" in line[-1]
    for part in ("The microphone does not work.", line[0], line[-1]):
        assert len({say(part, lang) for lang in LANGS}) == len(LANGS)
