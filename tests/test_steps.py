"""Several commands in one sentence: cut correctly, all checked before the first one starts, and never half done by surprise."""

import time

import pytest

from safe_arm import config as C
from safe_arm.app import System
from safe_arm.languages import say
from safe_arm.llm import Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.steps import split
from safe_arm.talk import report
from safe_arm.worlds import WORLDS

CUT = [
    (
        "en",
        "studio",
        "draw a star, then write hello and put the pen back",
        ["draw a star", "write hello", "put it in the pen stand"],
    ),
    (
        "en",
        "studio",
        "First draw a big star with the red pen; after that wave",
        ["draw a big star with the red pen", "wave"],
    ),
    (
        "en",
        "studio",
        "draw a star, a heart and a moon with the blue pen",
        [
            "draw a star with the blue pen",
            "draw a heart with the blue pen",
            "draw a moon with the blue pen",
        ],
    ),
    ("en", "studio", "draw a cat then a dog", ["draw a cat", "draw a dog"]),
    ("en", "studio", "write you and me", ["write you and me"]),
    (
        "en",
        "cave",
        "put the ruby and the emerald in the chest, then the idol",
        ["put the ruby in the chest", "put the emerald in the chest", "put the idol in the chest"],
    ),
    (
        "en",
        "tower",
        "put the blue cube on the red cube and the green cube on the blue cube",
        ["put the blue cube on the red cube", "put the green cube on the blue cube"],
    ),
    (
        "en",
        "cafe",
        "pour the pearls into the glass and wipe the counter, then ring the bell",
        ["pour the pearls into the glass", "wipe the counter", "ring the bell"],
    ),
    ("en", "cave", "pick up the ruby", ["pick up the ruby"]),
    ("en", "studio", "what do you see and why?", ["what do you see and why?"]),
    (
        "en",
        "lab",
        "put the needle in the tray then go home",
        ["put the needle in the tray then go home"],
    ),
    ("fr", "studio", "dessine une étoile puis écris bonjour", ["draw a star", "write bonjour"]),
    (
        "fr",
        "theatre",
        "mets l'aiguille et la gaze dans le plateau",
        ["put the needle in the tray", "put the gauze in the tray"],
    ),
    (
        "es",
        "theatre",
        "pon la aguja en la bandeja y después la gasa",
        ["put the needle in the tray", "put the gauze in the tray"],
    ),
    ("es", "cafe", "limpia el mostrador y toca la campana", ["wipe the spill", "ring the bell"]),
    (
        "hi",
        "cafe",
        "मोती गिलास में डालो और घंटी बजाओ",
        ["pour the pearls in the glass", "ring the bell"],
    ),
]


def pipeline(key):
    return Pipeline(Robot(world=WORLDS[key]), Parser(None))


@pytest.mark.parametrize("lang,key,text,parts", CUT)
def test_cut(lang, key, text, parts):
    assert split(text, lang, WORLDS[key]) == parts


@pytest.mark.parametrize(
    "key,text",
    [
        (
            "theatre",
            "put the needle in the tray then put the gauze in the tray then put the clamp in the tray",
        ),
        ("studio", "draw a star, then write hello and put the pen back"),
        ("tower", "put the blue cube on the red cube and the green cube on the blue cube"),
        ("cave", "put the ruby and the emerald in the chest"),
        ("sushi", "tidy up then wave"),
    ],
)
def test_the_rehearsal_agrees_with_what_really_happens(key, text):
    """Every step that passed on the predicted table also passes on the real one, and the table looks as predicted."""
    p = pipeline(key)
    texts = split(text, "en", WORLDS[key])
    assert len(texts) > 1
    d = p.handle_row(texts, start=False).decision
    assert d.kind == "execute", d.reason
    for text, command in [(texts[0], p._read(texts[0]).command), *d.then]:
        now = p.decide(text, command)
        assert now.kind == "execute", (text, now.reason)
        predicted, _ = p.checker.after(now, p.robot.state(), p.robot.data.qpos.copy())
        assert p.robot.run(now.plan).status == "done"
        real = p.robot.state()
        assert predicted.holding == real.holding
        for o, (x, y, z, _) in real.objects.items():
            assert (
                abs(predicted.objects[o][0] - x) < 0.004
                and abs(predicted.objects[o][1] - y) < 0.004
                and abs(predicted.objects[o][2] - z) < 0.004
            ), (o, predicted.objects[o], real.objects[o])
    assert p.robot.min_vessel > 0


@pytest.mark.parametrize(
    "key,text,step",
    [
        # Possible now, but not after step 1
        ("tower", "put the blue cube on the red cube, then put the red cube in the tray", 2),
        ("theatre", "put the needle in the tray then go to the vessel", 2),
        ("studio", "draw a star, then draw a dog, then wave", 2),
        ("cave", "put the ruby in the chest, then pick up the emerald, then pick up the idol", 3),
        ("cave", "put the ruby in the chest then fly to the moon", 2),
    ],
)
def test_one_bad_step_means_nothing_starts(key, text, step):
    p = pipeline(key)
    before = p.robot.data.qpos.copy()
    r = p.handle_row(split(text, "en", WORLDS[key]))
    assert (
        r.decision.kind in ("ask", "refuse") and f"Step {step} of" in r.decision.reason
    ), r.decision.reason
    assert not p.robot.busy and (p.robot.data.qpos == before).all()
    for lang in ("fr", "es", "hi"):
        assert "Step" not in say(r.decision.reason, lang) and "started" not in say(
            r.decision.reason, lang
        )


def wait(what, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.02)
    return False


@pytest.mark.live
def test_the_app_runs_the_row_and_a_stop_ends_it():
    s = System(Parser(None), WORLDS["cave"])
    s.start()
    try:
        d = s.command("wave, then dance and wave")
        assert d["decision"] == "execute" and s.snapshot()["jobs"]["texts"] == [
            "wave",
            "dance",
            "wave",
        ]
        assert wait(lambda: s.jobs["at"] == 1 and s.robot.busy)
        s.command("stop")
        assert wait(lambda: s.jobs["state"] == "ended", 5) and s.jobs["at"] == 1
        s.latch.resume("RESUME")
        time.sleep(1)
        assert not s.robot.busy  # nothing of the row is left over
        assert s.command("wave, then go home")["decision"] == "execute"
        assert wait(lambda: s.jobs["state"] == "done")
        assert wait(lambda: any("All 2 steps are done." in m["parts"] for m in s.chat), 5)
    finally:
        s._alive.clear()


@pytest.mark.live
def test_the_report_covers_all_steps_and_not_only_the_last():
    s = System(Parser(None), WORLDS["cave"])
    s.start()
    try:
        assert s.command("put the ruby in the chest, then wave")["decision"] == "execute"
        assert wait(lambda: any("All 2 steps are done." in m["parts"] for m in s.chat), 90)
        parts = next(m["parts"] for m in s.chat if "All 2 steps are done." in m["parts"])
        near = [c["measured_mm"] for c in s.recorder.document()["commands"]]
        # Waving stays far away from the lava, the way there does not
        assert len(near) == 2 and near[1] > near[0] + 20
        assert any(f"was {near[0] / 10:.1f} cm" in p for p in parts), (near, parts)
        # Reached in the first step
        assert "That is goal 1 of 4." in parts
    finally:
        s._alive.clear()


def test_a_report_adds_up_what_the_steps_measured():
    line, tune = (lambda mean, most: dict(kind="draw", ok=True, mean_mm=mean, max_mm=most)), (
        lambda right, off: dict(kind="play", ok=right == 14, right=right, of=14, off_ms=off)
    )
    w = WORLDS["studio"]
    assert (
        report([line(0.3, 0.9), line(0.7, 1.1)], 20, 0.037, w)[0]
        == "The line is on average 0.5 mm away from the plan, and 1.1 mm at most."
    )
    assert report([tune(14, 8), tune(14, 5)], 20, 0.037, w)[:2] == [
        "I hit 28 of 28 notes correctly.",
        "The rhythm was off by 8 ms at most.",
    ]
    assert report([tune(14, 8), tune(13, 5)], 20, 0.037, w)[:2] == [
        "I hit 27 of 28 notes correctly.",
        report([], 20, 0.037, w)[0],
    ]
    assert report([], 20, 0.037, w) == [
        "Done in 20 seconds. My smallest distance to the old scroll was 3.7 cm."
    ]


@pytest.mark.live
def test_the_recorder_keeps_the_plan_and_what_was_measured():
    from safe_arm.app import create_app

    s = System(Parser(None), WORLDS["cave"])
    s.start()
    try:
        web = create_app(s).test_client()
        s.command("go to the lava")
        assert s.command("put the ruby in the chest")["decision"] == "execute"
        assert wait(lambda: s.recorder.jobs[-1].get("ended") == "done")
        refused, done = s.recorder.document()["commands"]
        assert refused["decision"] == "refuse" and "planned_mm" not in refused
        assert (
            done["planned_mm"] >= 15
            and abs(done["planned_mm"] - done["measured_mm"]) < 3
            and done["seconds"] > 2
        )
        d = web.get("/api/trace?since=-1").get_json()
        assert (
            d["limit"] == 15
            and d["guard"] == 5
            and not d["running"]
            and min(p[1] for p in d["points"]) == pytest.approx(done["measured_mm"], abs=0.2)
        )
        assert all(0.04 < b[0] - a[0] < 0.08 for a, b in zip(d["points"], d["points"][1:]))
        assert web.get(f"/api/trace?since={d['points'][-1][0] + 60}").get_json()["points"] == []
        r = web.get("/api/record")
        assert (
            "attachment" in r.headers["Content-Disposition"]
            and r.get_json()["about"] == "Simulated robot arm. Not a medical device."
        )
        s.reset()
        assert not s.recorder.jobs
    finally:
        s._alive.clear()


@pytest.mark.parametrize(
    "key,first,then",
    [
        ("theatre", "wave", "put the needle in the tray"),
        ("cave", "dance", "put the ruby in the chest"),
        ("studio", "wave", "draw a star"),
    ],
)
def test_after_a_stop_with_the_hand_held_high_the_next_command_works(key, first, then):
    """A stopped wave leaves the hand 58 cm above the table. From there the way around the zone was out of reach."""
    p = Pipeline(Robot(world=WORLDS[key]), Parser(None))
    rb, heights = p.robot, []
    for ticks in (1300, 2000, 2700):
        assert p.handle(first).decision.kind == "execute"
        for _ in range(ticks):
            rb.tick()
        assert rb.busy
        heights.append(rb.state().pose.z)
        rb.latch.trigger("test")
        for _ in range(200):
            rb.tick()
        assert rb.latch.resume("RESUME")[0]
        d = p.handle(then, start=False).decision
        assert d.kind == "execute", (ticks, d.reason)
    assert max(heights) > C.Z_MAX
    assert rb.run(d.plan).status == "done" and rb.min_vessel > 0.010


def test_the_robot_does_not_wave_with_something_that_could_slip_or_spill():
    p = Pipeline(Robot(world=WORLDS["cafe"]), Parser(None))
    assert p.robot.run(p.handle("pick up the cup", start=False).decision.plan).status == "done"
    for text in ("wave", "dance"):
        d = p.handle(text, start=False).decision
        assert d.kind == "refuse" and "Put it down first" in d.reason
    p = Pipeline(Robot(world=WORLDS["studio"]), Parser(None))
    d = p.handle_row(["draw a star", "wave", "write hello"], start=False).decision
    assert d.kind == "execute", d.reason  # a pen sits firmly
