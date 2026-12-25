"""The script that downloads the models, tried with a small server on this computer."""

import hashlib
import importlib.util
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "get_models.py"
DATA = bytes(range(256)) * 9000  # 2.3 MB
SUM = hashlib.sha256(DATA).hexdigest()


@pytest.fixture(scope="module")
def fetch():
    spec = importlib.util.spec_from_file_location("get_models", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.fetch


@pytest.fixture(scope="module")
def server():
    class Files(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.headers.get("Range"))
            start = int(asked[-1][6:-1]) if asked[-1] and "whole" not in self.path else 0
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(DATA) - start))
            self.end_headers()
            self.wfile.write(DATA[start : 1_500_000 if "breaks" in self.path else None])

        def log_message(self, *_):
            pass

    asked = []
    s = HTTPServer(("127.0.0.1", 0), Files)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}/", asked
    s.shutdown()


def test_a_download_that_breaks_off_goes_on_where_it_stopped(fetch, server, tmp_path):
    url, asked = server
    with pytest.raises(RuntimeError, match="broke off"):
        fetch(url + "breaks", tmp_path / "model.bin", SUM)
    assert not (tmp_path / "model.bin").exists()
    assert fetch(url + "good", tmp_path / "model.bin", SUM).read_bytes() == DATA
    assert asked[-1] == "bytes=1500000-"
    assert [p.name for p in tmp_path.iterdir()] == ["model.bin"]


def test_a_server_that_cannot_go_on_starts_again(fetch, server, tmp_path):
    (tmp_path / "model.bin.part").write_bytes(DATA[:1000])
    assert fetch(server[0] + "whole", tmp_path / "model.bin", SUM).read_bytes() == DATA


def test_a_wrong_file_is_thrown_away(fetch, server, tmp_path):
    with pytest.raises(RuntimeError, match="checksum"):
        fetch(server[0] + "good", tmp_path / "model.bin", "0" * 64)
    assert not list(tmp_path.iterdir())
