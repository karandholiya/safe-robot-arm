"""The local web interface.  python -m safe_arm.app [port]  ->  http://127.0.0.1:8765

Only reachable from this computer. Everything it does is in system.py, this file only passes it on.
"""

from __future__ import annotations

import json
import math
import socket
import sys
import threading
import time
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory

from .languages import say
from .llm import Parser
from .system import System
from .worlds import WORLDS

PORT = 8765
WEB = Path(__file__).resolve().parent / "web"


def create_app(system: System, port: int = PORT) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 4096
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}", "localhost"}

    @app.before_request
    def only_this_computer():
        # Stops other websites open in the browser from sending commands to the robot.
        if request.host not in hosts:
            return jsonify(error="wrong host"), 403
        if request.method == "POST" and not request.is_json:
            return jsonify(error="JSON only"), 415

    def body(key, kind, default):
        data = request.get_json(silent=True)
        v = data.get(key, default) if isinstance(data, dict) else default
        return v if isinstance(v, kind) else default

    @app.get("/")
    def page():
        return send_from_directory(WEB, "index.html", max_age=0)

    @app.get("/web/<path:name>")
    def web_file(name):
        return send_from_directory(WEB, name, max_age=0)

    @app.get("/api/scene")
    def scene():
        return jsonify(system.scene())

    @app.get("/api/pose")
    def pose():
        have = lambda k: request.args.get(k, 0, int)
        return jsonify(system.pose(have("paper"), have("ink"), have("note")))

    @app.get("/api/path")
    def path():
        return jsonify(system.path)

    @app.get("/api/trace")
    def trace():
        return jsonify(system.recorder.since(request.args.get("since", -1.0, float)))

    @app.get("/api/record")
    def record():
        """Everything that was asked, decided and measured in this scene, as a file. It never leaves this computer by itself."""
        return Response(
            json.dumps(system.recorder.document(), indent=1, ensure_ascii=False),
            mimetype="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="safe-arm-{system.world.key}.json"',
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/camera.jpg")
    def camera_picture():
        jpeg = system.palm.jpeg
        return (
            Response(jpeg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})
            if jpeg
            else ("", 204)
        )

    @app.get("/api/eye.jpg")
    def eye_picture():
        """The newest picture of the arm's camera, with an outline around what was recognised."""
        jpeg = system.lookout.jpeg
        return (
            Response(jpeg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})
            if jpeg
            else ("", 204)
        )

    @app.post("/api/sight")
    def sight():
        ok, message = system.by_camera(body("on", bool, False))
        return jsonify(ok=ok, message=say(message, system.lang))

    @app.post("/api/act")
    def act():
        try:
            return jsonify(system.act(request.get_json(silent=True)))
        except ValueError as e:
            return jsonify(error=str(e).splitlines()[0]), 400

    @app.get("/api/state")
    def state():
        return jsonify(system.snapshot())

    @app.post("/api/command")
    def command():
        return jsonify(system.command(body("text", str, "")))

    @app.post("/api/stop")
    def stop():
        system.latch.trigger("stop button")
        return jsonify(ok=True)

    @app.post("/api/resume")
    def resume():
        ok, message = system.resume(body("confirm", str, ""))
        return jsonify(ok=ok, message=say(message, system.lang))

    @app.post("/api/reset")
    def reset():
        """Puts the scene back. Does not clear a stop."""
        system.reset()
        return jsonify(ok=True)

    @app.post("/api/world")
    def world():
        key = body("key", str, "")
        if key not in WORLDS:
            return jsonify(error="unknown scene"), 400
        system.load(key)
        return jsonify(ok=True)

    @app.post("/api/demo")
    def demo():
        system.play_demo()
        return jsonify(ok=True)

    @app.post("/api/live")
    def live():
        ok, message = system.live(body("mode", str, "off"))
        return jsonify(ok=ok, message=say(message, system.lang))

    @app.post("/api/aim")
    def aim():
        x, y = float(body("x", (int, float), 0.3)), float(body("y", (int, float), 0.0))
        if system.live_mode == "mouse" and math.isfinite(x) and math.isfinite(y):
            system.aim(x, y)
        return jsonify(ok=True)

    @app.post("/api/press")
    def press():
        """The mouse button goes down or up. The place is sent along, so a quick click is never too early."""
        x, y = body("x", (int, float), None), body("y", (int, float), None)
        if system.live_mode != "mouse":
            return jsonify(used=False)
        if x is not None and y is not None and math.isfinite(x) and math.isfinite(y):
            system.aim(float(x), float(y))
        return jsonify(used=system.press(body("down", bool, False)))

    @app.post("/api/grab")
    def grab():
        return jsonify(system.grab())

    @app.post("/api/lang")
    def lang():
        return jsonify(ok=system.set_language(body("lang", str, "")))

    @app.post("/api/speaking")
    def speaking():
        """The page reads an answer aloud. Until it ends, the microphone only listens for stop words."""
        system._quiet_until = time.time() + 25 if body("on", bool, False) else time.time() + 0.6
        return jsonify(ok=True)

    @app.post("/api/camera")
    def camera():
        (system.palm.start if body("on", bool, False) else system.palm.stop)()
        return jsonify(ok=True)

    @app.post("/api/voice")
    def voice():
        (system.voice.start if body("on", bool, False) else system.voice.stop)()
        return jsonify(ok=True)

    return app


def in_use(port: int) -> bool:
    """Windows lets two programs share an address, and then the page may talk to the wrong robot."""
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main() -> None:
    import logging

    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    if in_use(port):
        sys.exit(
            f"Something already runs at http://127.0.0.1:{port}, perhaps this program.\n"
            f"Open that page, or choose another number: python -m safe_arm.app {port + 1}"
        )
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    print("Loading ...", flush=True)
    system = System(Parser(None), WORLDS["theatre"])
    system.start()
    # The page does not wait for it
    threading.Thread(target=system.load_model, name="model", daemon=True).start()
    print(f"Simulation only, not a medical device.\nOpen http://127.0.0.1:{port}", flush=True)
    create_app(system, port).run("127.0.0.1", port, threaded=True)


if __name__ == "__main__":
    main()
