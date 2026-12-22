import ast
from pathlib import Path

import numpy as np
import pytest

from safe_arm import config as C
from safe_arm.stop import StopLatch
from safe_arm.voice import BLOCK, RATE, WHISPER, Listener, Transcriber


def listen(texts, seconds=1.0):
    """Feeds silence, a tone, then silence. The fake model returns the given texts in order."""
    latch, heard, replies = StopLatch(), [], iter(texts)
    ear = Listener(latch, lambda t: heard.append((t, latch.is_set())))
    ear.transcribe = lambda audio, quick=False: next(replies)
    tone = 0.1 * np.sin(np.arange(int(seconds * RATE)) * 0.2)
    sound = np.concatenate([np.zeros(RATE // 2), tone, np.zeros(RATE)]).astype(np.float32)
    for i in range(0, len(sound) - BLOCK, BLOCK):
        ear.feed(sound[i:i + BLOCK])
    return latch, heard


def test_command_is_passed_on():
    latch, heard = listen(["go home"], 0.4)
    assert heard == [("go home", False)] and not latch.is_set()


def test_stop_sets_the_latch_before_anything_else_sees_the_text():
    _, heard = listen(["stop"], 0.4)
    assert heard == [("stop", True)]


def test_stop_is_caught_while_still_talking():
    latch, heard = listen(["well then stop", "well then stop", "well then stop", "well then stop", "something else"], 2.0)
    assert latch.is_set() and latch.info.source == "voice"


def test_silence_does_nothing():
    latch, heard = listen([], 0.0)
    assert not heard and not latch.is_set()


def test_voice_code_is_independent_of_the_language_model():
    tree = ast.parse((Path(C.ROOT) / "safe_arm" / "voice.py").read_text("utf-8"))
    used = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not used & {"llm", "rules", "safety", "pipeline"}


@pytest.mark.model
@pytest.mark.skipif(not (WHISPER / "model.bin").exists(), reason="speech model not downloaded")
def test_real_whisper_hears_nothing_in_silence():
    assert Transcriber()(np.zeros(RATE, np.float32)) == ""
