import socket
import time

import pytest

from safe_arm.app import System, create_app, in_use, main
from safe_arm.llm import Parser

pytestmark = pytest.mark.live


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
    assert c.get("/api/state", **H).json["stopped"]  # a reset does not clear a stop
    assert c.post("/api/resume", json={"confirm": "RESUME"}, **H).json["ok"]
    assert not s.robot.busy  # nothing restarts by itself


def test_page_gets_everything_it_draws(web):
    s, c = web
    for f in (
        "app.js",
        "stage.js",
        "kits.js",
        "real.js",
        "post.js",
        "app.css",
        "vendor/three.module.js",
    ):
        assert c.get(f"/web/{f}", **H).status_code == 200, f
    assert c.get("/web/../app.py", **H).status_code == 404
    scene, pose = c.get("/api/scene", **H).json, c.get("/api/pose", **H).json
    assert len(pose["bodies"]) == len(scene["bodies"]) and len(pose["bodies"][0]) == 7
    assert {"needle_hub", "gauze_pad", "vessel_zone", "table"} <= {
        g["name"] for g in scene["geoms"]
    }


def test_click_goes_through_the_checker(web):
    s, c = web
    c.post("/api/reset", json={}, **H)
    act = lambda **k: c.post("/api/act", json=k, **H)
    bad = act(action="pick_and_place", object="needle", position_cm=dict(x=40, y=0)).json
    assert bad["decision"] == "refuse" and not s.robot.busy
    # The refused path can be shown
    assert not c.get("/api/path", **H).json["ok"]
    assert act(action="fly").status_code == 400
    assert act(action="pick", object="needle", speed=9).status_code == 400
    ok = act(action="pick_and_place", object="gauze", target="tray").json
    assert ok["decision"] == "execute" and ok["source"] == "click" and s.robot.busy
    c.post("/api/reset", json={}, **H)


def test_other_websites_cannot_send_commands(web):
    _, c = web
    assert (
        c.post("/api/command", data="text=go home", content_type="text/plain", **H).status_code
        == 415
    )
    assert (
        c.post("/api/command", json={"text": "go home"}, base_url="http://evil.example").status_code
        == 403
    )


@pytest.mark.parametrize("junk", [{}, {"text": 5}, {"text": ""}, [1, 2]])
def test_junk_input_is_handled(web, junk):
    _, c = web
    r = c.post("/api/command", json=junk, **H)
    assert r.status_code == 200 and r.json["decision"] == "ask"


def test_every_scene_opens_and_draws(web):
    s, c = web
    for key in ("space", "tower", "theatre", "lab"):
        assert c.post("/api/world", json={"key": key}, **H).status_code == 200
        scene, pose, state = (c.get(f"/api/{p}", **H).json for p in ("scene", "pose", "state"))
        assert scene["world"] == pose["world"] and len(scene["bodies"]) == len(pose["bodies"])
        assert (
            state["world"]["key"] == key
            and state["mission"]["goals"]
            and not state["mission"]["complete"]
        )
    assert c.post("/api/world", json={"key": "../x"}, **H).status_code == 400


def test_mouse_control_grabs_and_stop_ends_it(web):
    s, c = web
    c.post("/api/reset", json={}, **H)
    assert c.post("/api/live", json={"mode": "mouse"}, **H).json["ok"]
    assert "Nothing to grab" in c.post("/api/grab", json={}, **H).json["message"]
    x, y, *_ = s.robot.state().objects["gauze"]
    c.post("/api/aim", json={"x": x, "y": y}, **H)
    tip = lambda: s.robot.data.site_xpos[s.robot.scene.tcp]
    assert wait(lambda: abs(tip()[0] - x) + abs(tip()[1] - y) < 0.03)
    assert c.post("/api/grab", json={}, **H).json["decision"] == "execute"
    assert wait(lambda: s.robot.holding == "gauze" and not s.robot.busy)
    c.post("/api/aim", json={"x": 0.3, "y": 0.26}, **H)
    # It went round the zone by itself
    assert wait(lambda: abs(tip()[1] - 0.26) < 0.03)
    assert (
        c.post("/api/grab", json={}, **H).json["reason"].startswith("Putting the gauze in the tray")
    )
    assert wait(lambda: not s.robot.busy)
    assert c.get("/api/state", **H).json["mission"]["goals"][1]["done"]
    c.post("/api/stop", json={}, **H)
    assert wait(lambda: c.get("/api/pose", **H).json["live"] == "off", 1)
    assert not c.post("/api/live", json={"mode": "mouse"}, **H).json["ok"]
    c.post("/api/resume", json={"confirm": "RESUME"}, **H)
    c.post("/api/reset", json={}, **H)


def test_you_can_take_over_from_the_demo(web):
    s, c = web
    c.post("/api/demo", json={}, **H)
    assert wait(lambda: s.robot.busy, 3) and c.get("/api/pose", **H).json["demo"]
    c.post("/api/reset", json={}, **H)
    assert not c.get("/api/pose", **H).json["demo"]
    time.sleep(1.6)
    assert not s.robot.busy


def test_a_failed_move_is_reported(web):
    s, c = web
    c.post("/api/reset", json={}, **H)
    assert (
        c.post("/api/act", json={"action": "pick", "object": "gauze"}, **H).json["decision"]
        == "execute"
    )
    with s.robot.lock:  # someone takes it away
        a = s.robot.scene.obj_q["gauze"]
        s.robot.data.qpos[a : a + 2] = 0.55, 0.40
    assert wait(lambda: c.get("/api/state", **H).json["message"])
    m = c.get("/api/state", **H).json["message"]
    assert m["kind"] == "failed" and "gauze" in m["text"]
    c.post("/api/reset", json={}, **H)


def test_the_label_says_exactly_what_a_grab_does_and_aim_locks_on(web):
    s, c = web
    c.post("/api/world", json={"key": "cave"}, **H)
    c.post("/api/live", json={"mode": "mouse"}, **H)
    x, y, *_ = s.robot.state().objects["ruby"]
    c.post("/api/aim", json={"x": x + 0.02, "y": y - 0.01}, **H)  # a little beside it
    pose = c.get("/api/pose", **H).json
    assert pose["hint"] == "grab the ruby" and abs(pose["aim"][0] - x) < 1e-3
    # No need to wait for the arm
    r = c.post("/api/grab", json={}, **H).json
    assert (
        r["command"]["action"] == "pick"
        and r["command"]["object"] == "ruby"
        and r["decision"] == "execute"
    )
    assert wait(lambda: s.robot.holding == "ruby" and not s.robot.busy)
    c.post("/api/aim", json={"x": 0.17, "y": 0.25}, **H)
    assert c.get("/api/pose", **H).json["hint"] == "put it on the altar"
    c.post("/api/aim", json={"x": 0.30, "y": 0.26}, **H)
    assert c.get("/api/pose", **H).json["hint"] == "put it in the chest"
    c.post("/api/world", json={"key": "lab"}, **H)


def test_mistakes_are_counted_but_a_stop_is_not_one(web):
    s, c = web
    c.post("/api/reset", json={}, **H)
    slips = lambda: c.get("/api/state", **H).json["mission"]["slips"]
    c.post("/api/stop", json={}, **H)
    time.sleep(0.1)
    c.post("/api/resume", json={"confirm": "RESUME"}, **H)
    assert slips() == 0
    c.post("/api/command", json={"text": "put the needle on the vessel"}, **H)
    assert slips() == 1
    c.post("/api/reset", json={}, **H)
    assert slips() == 0


def test_a_second_start_is_noticed(monkeypatch):
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        other.listen()
        port = other.getsockname()[1]
        monkeypatch.setattr("sys.argv", ["app", str(port)])
        with pytest.raises(SystemExit, match="already runs"):
            main()
    assert not in_use(port)
