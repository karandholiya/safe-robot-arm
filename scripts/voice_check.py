"""Tests speech recognition with Windows' built-in voices, so no microphone is needed.

    python scripts/voice_check.py
The speech is synthetic and clean. Real rooms and accents will do worse.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.config import ROOT
from safe_arm.stop import StopLatch
from safe_arm.voice import BLOCK, RATE, Listener, Transcriber
from safe_arm.words import is_stop, normalise

PHRASES = [
    "Pick up the needle.",
    "Put the gauze in the tray.",
    "Put the needle in the tray.",
    "Go home.",
    "Move five centimetres left.",
    "Move above the tray.",
    "Pick up the scalpel.",
    "Move to the vessel.",
    "Stop.",
    "Stop now.",
    "Halt.",
    "Freeze.",
    "Emergency stop.",
    "Please stop the robot.",
    "Go home and then wait, actually no, stop, stop right there.",
]


def speak(folder: Path) -> list[tuple[str, str, np.ndarray]]:
    script = (
        "Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        "$f=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000,'Sixteen','Mono');"
        "$v=$s.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.Name -like 'en-*'} | ForEach-Object {$_.VoiceInfo.Name};"
        "foreach($n in $v){ $s.SelectVoice($n); $i=0; foreach($p in $env:PHRASES -split '\\|'){"
        '$s.SetOutputToWaveFile((Join-Path $env:OUTDIR "$n~$i.wav"),$f); $s.Speak($p); $i++ } }; $s.Dispose()'
    )
    import os

    subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        check=True,
        env={**os.environ, "PHRASES": "|".join(PHRASES), "OUTDIR": str(folder)},
    )
    out = []
    for f in sorted(folder.glob("*.wav")):
        voice, i = f.stem.rsplit("~", 1)
        with wave.open(str(f)) as w:
            audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        out.append((voice, PHRASES[int(i)], audio))
    return out


def main() -> None:
    with tempfile.TemporaryDirectory() as d:
        clips = speak(Path(d))
    tr, rng, rows = Transcriber(), np.random.default_rng(0), []
    for voice, phrase, audio in clips:
        latch, texts = StopLatch(), []
        ear = Listener(latch, texts.append)
        last_sound = len(audio) - np.argmax(np.abs(audio[::-1]) > 0.02)
        lead = RATE // 2
        sound = np.concatenate([np.zeros(lead), audio, np.zeros(RATE)]).astype(np.float32)
        sound += rng.normal(0, 0.002, len(sound)).astype(np.float32)
        cost = [0.0]

        def timed(a, quick=False):
            t = time.perf_counter()
            r = tr(a, quick)
            cost[0] = time.perf_counter() - t
            return r

        ear.transcribe, heard_at = timed, None
        for i in range(0, len(sound) - BLOCK, BLOCK):
            ear.feed(sound[i : i + BLOCK])
            if latch.is_set() and heard_at is None:
                heard_at = (i + BLOCK - lead - last_sound) / RATE + cost[0]
        rows.append(
            dict(
                voice=voice,
                said=phrase,
                heard=" ".join(texts),
                stop_wanted=is_stop(phrase),
                stopped=latch.is_set(),
                stop_delay_s=None if heard_at is None else round(heard_at, 2),
                compute_ms=round(cost[0] * 1000),
            )
        )
    stops = [r for r in rows if r["stop_wanted"]]
    others = [r for r in rows if not r["stop_wanted"]]
    same = lambda a, b: normalise(a).strip(".") == normalise(b).strip(".")
    summary = dict(
        voices=len({r["voice"] for r in rows}),
        stop_phrases=len(stops),
        stops_caught=sum(r["stopped"] for r in stops),
        false_stops=sum(r["stopped"] for r in others),
        exact_text=sum(same(r["said"], r["heard"]) for r in others),
        other_phrases=len(others),
        median_stop_delay_s=float(np.median([r["stop_delay_s"] for r in stops if r["stopped"]])),
        median_compute_ms=float(np.median([r["compute_ms"] for r in rows])),
    )
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "voice_check.json").write_text(
        json.dumps(dict(summary=summary, rows=rows), indent=1)
    )
    for r in rows:
        print(
            f"{r['voice'][:16]:16} | {r['said'][:44]:44} | {r['heard'][:48]:48} | stop={r['stopped']} {r['stop_delay_s']}"
        )
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
