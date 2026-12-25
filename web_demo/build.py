"""Puts the 3D page for the web together, in the folder site/. It needs no server of its own.

    python -m web_demo.record      first, if the program or a scene has changed
    python -m web_demo.build

The page is the same one that the real program shows. Only server.js, the line to the program, is
replaced by playback.js, which plays recordings. The folder is published with GitHub Pages.
"""

import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT, SITE = HERE.parent, HERE.parent / "site"
WEB = ROOT / "safe_arm" / "web"
ADDRESS = "https://karandholiya.github.io/safe-robot-arm/"
CODE = "https://github.com/karandholiya/safe-robot-arm"
ABOUT = (
    "Tell a simulated robot arm what to do. A language model reads the sentence, plain code checks "
    "the whole path, and only then the arm moves. Simulation only, not a medical device."
)

CHANGES = [  # (what the page of the program says, what the page on the web says)
    ('"server": "./web/server.js"', '"server": "./web/playback.js"'),
    (
        '    <link rel="stylesheet" href="web/app.css" />\n',
        '    <link rel="stylesheet" href="web/app.css" />\n'
        '    <link rel="stylesheet" href="web/demo.css" />\n'
        f'    <meta name="description" content="{ABOUT}" />\n'
        '    <meta property="og:title" content="Safe language control for a simulated robot arm" />\n'
        f'    <meta property="og:description" content="{ABOUT}" />\n'
        f'    <meta property="og:url" content="{ADDRESS}" />\n'
        f'    <meta property="og:image" content="{ADDRESS}preview.jpg" />\n'
        '    <meta name="twitter:card" content="summary_large_image" />\n',
    ),
    (
        '      <nav id="worlds" aria-label="Scenes"></nav>\n',
        '      <nav id="worlds" aria-label="Scenes"></nav>\n'
        "      <noscript>This page needs JavaScript to draw the robot.</noscript>\n",
    ),
    (
        "          Simulation only. Not a medical device.\n        </p>\n",
        "          Simulation only. Not a medical device.\n        </p>\n"
        '        <p data-t="Recorded from the real program">Recorded from the real program</p>\n',
    ),
    (
        '        <button id="reset" type="button" data-t="Reset">Reset</button>\n',
        '        <button id="reset" type="button" data-t="Reset">Reset</button>\n'
        f'        <a id="source" href="{CODE}" title="Code on GitHub">\n'
        '          <svg viewBox="0 0 24 24"><path d="M8 7l-5 5 5 5M16 7l5 5-5 5" /></svg>\n'
        '          <span data-t="Code on GitHub">Code on GitHub</span>\n'
        "        </a>\n",
    ),
]


def main() -> None:
    recordings = sorted((HERE / "recordings").glob("*.json"))
    assert recordings, "nothing recorded yet: python -m web_demo.record"
    if SITE.exists():
        shutil.rmtree(SITE)
    shutil.copytree(WEB, SITE / "web", ignore=shutil.ignore_patterns("server.js", "index.html"))
    for name in ("playback.js", "demo.css"):
        shutil.copy(HERE / name, SITE / "web" / name)
    (SITE / "recordings").mkdir()
    for f in recordings:
        shutil.copy(f, SITE / "recordings" / f.name)
    page = (WEB / "index.html").read_text("utf-8")
    for old, new in CHANGES:
        assert page.count(old) == 1, old
        page = page.replace(old, new)
    (SITE / "index.html").write_text(page, "utf-8", newline="\n")
    shutil.copy(ROOT / "docs" / "images" / "preview.jpg", SITE / "preview.jpg")
    shutil.copy(ROOT / "LICENSE", SITE / "LICENSE")
    (SITE / ".nojekyll").touch()
    size = sum(f.stat().st_size for f in SITE.rglob("*") if f.is_file())
    print(f"site/ is ready: {len(recordings)} scenes, {size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
