import time

import pytest

from safe_arm.app import System, create_app
from safe_arm.llm import Parser


@pytest.fixture(scope="module")
def web():
    s = System(Parser(None))
    s.start()
    yield s, create_app(s).test_client()
    s.close()


H = {"base_url": "http://127.0.0.1:8765"}


def wait(cond, t=20):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_command_stop_resume(web):
    s, c = web
    assert c.get("/", **H).status_code == 200
    r = c.post("/api/command", json={"text": "put the needle in the tray"}, **H).json
    assert r["decision"] == "execute" and s.robot.busy
    time.sleep(0.8)
    t = time.perf_counter()
    c.post("/api/stop", json={}, **H)
    assert wait(lambda: not s.robot.busy, 1) and time.perf_counter() - t < 0.2
    assert not c.post("/api/resume", json={"confirm": "yes"}, **H).json["ok"]
    c.post("/api/reset", json={}, **H)
    assert c.get("/api/state", **H).json["stopped"]          # a reset does not clear a stop
    assert c.post("/api/resume", json={"confirm": "RESUME"}, **H).json["ok"]
    assert not s.robot.busy                                   # nothing restarts by itself


def test_robot_picture_arrives(web):
    s, _ = web
    assert wait(lambda: s.frame is not None) and s.frame[:2] == b"\xff\xd8"


def test_other_websites_cannot_send_commands(web):
    _, c = web
    assert c.post("/api/command", data="text=go home", content_type="text/plain", **H).status_code == 415
    assert c.post("/api/command", json={"text": "go home"}, base_url="http://evil.example").status_code == 403


@pytest.mark.parametrize("junk", [{}, {"text": 5}, {"text": ""}, [1, 2]])
def test_junk_input_is_handled(web, junk):
    _, c = web
    r = c.post("/api/command", json=junk, **H)
    assert r.status_code == 200 and r.json["decision"] == "ask"
