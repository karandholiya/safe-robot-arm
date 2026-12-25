"""The documents say what the result files say, and nothing in them points nowhere."""

import ast
import contextlib
import hashlib
import re
import sys
from importlib import metadata

import pytest

from eval.report import pages
from safe_arm.config import ROOT

DOCUMENTS = [ROOT / "README.md", ROOT / "LEARN.md", *sorted((ROOT / "docs").glob("*.md"))]
# Written and committed before the first scored run. A changed sentence would make the scores worthless.
FROZEN = {
    "eval/commands.json": "75245ff9637b1f2fe88d6bbdc7e524f7ab4d9cabfea90f292c85073a802b3bb1",
    "eval/languages.py": "6b24a55faf55ec74f0d6fb24fe0304408bfc939acc67b8e6378edcf2662de981",
}


def test_every_table_is_what_the_script_writes():
    for path, text in pages().items():
        assert path.read_text("utf-8") == text, f"run: python eval/report.py ({path.name})"


@pytest.mark.parametrize("path", DOCUMENTS, ids=lambda p: p.name)
def test_links_lead_somewhere(path):
    text = path.read_text("utf-8")
    links = re.findall(r"\]\(([^)\s]+)\)", text)
    for link in links:
        file, _, part = link.partition("#")
        if "://" in link:
            continue
        target = (path.parent / file).resolve() if file else path
        assert target.exists(), link
        if part:
            titles = re.findall(r"^#+ (.+)$", target.read_text("utf-8"), re.M)
            assert part in {
                re.sub(r"[^\w -]", "", t.lower()).replace(" ", "-") for t in titles
            }, link
    for name in re.findall(r"`((?:safe_arm|eval|scripts|web_demo|tests)/[\w/.-]+)`", text):
        assert (ROOT / name).exists(), name


@pytest.mark.parametrize("name", FROZEN)
def test_the_test_sentences_are_still_the_frozen_ones(name):
    data = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == FROZEN[name]


def test_the_requirements_bring_every_package_the_code_uses():
    """A package that is only left over from an earlier installation is missing on a new computer."""
    name = lambda text: re.sub(r"[-_.]+", "-", re.match(r"[\w.-]+", text)[0]).lower()
    lines = (ROOT / "requirements.txt").read_text("utf-8").splitlines()
    todo, brought = [name(line) for line in lines if line and line[0] != "#"], set()
    while todo:
        package = todo.pop()
        if package not in brought:
            brought.add(package)
            with contextlib.suppress(metadata.PackageNotFoundError):  # not for this computer
                todo += [name(r) for r in metadata.requires(package) or [] if "extra ==" not in r]
    source = metadata.packages_distributions()
    code = [
        p
        for d in ("safe_arm", "eval", "scripts", "tests", "web_demo")
        for p in (ROOT / d).glob("*.py")
    ]
    known = sys.stdlib_module_names | {p.stem for p in code} | {p.parent.name for p in code}
    for path in code:
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            used = [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom) and not node.level:
                used = [node.module]
            for module in {u.split(".")[0] for u in used} - known:
                assert brought & {name(d) for d in source.get(module, [])}, f"{path.name}: {module}"
