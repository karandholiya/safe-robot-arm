"""Voice input with a small Whisper model on the CPU.

The microphone is cut into utterances by loudness. Whisper writes each one down.
Stop words go straight to the stop latch and never reach the language model.
French, Spanish and Hindi use a larger model, which is loaded when one of them is chosen.
Long sentences are also checked for stop words while the person is still talking.
"""

from __future__ import annotations

import queue
import threading
import time

import numpy as np

from .config import MODEL_DIR
from .stop import StopLatch
from .words import is_stop

WHISPER = MODEL_DIR / "whisper-base.en"
WHISPER_MORE = MODEL_DIR / "whisper-small"  # for the other languages
RATE = 16000
BLOCK = 480  # 30 ms
END_SILENCE = 0.45  # seconds of quiet that end an utterance
MAX_LEN = 8.0
PEEK_EVERY = 0.6  # how often to look for "stop" during speech
GONE = 2.0  # seconds without any sound data, not even silence
PROMPT = "Stop. Pick up the needle. Put the gauze in the tray. Move 5 cm left. Go home."
PROMPTS = {
    "en": PROMPT,
    "fr": "Arrête. Prends l'aiguille. Mets la compresse dans le plateau. Dessine un chat. Joue une chanson.",
    "es": "Para. Coge la aguja. Pon la gasa en la bandeja. Dibuja un gato. Toca una canción.",
    "hi": "रुको। सुई उठाओ। पट्टी को ट्रे में रखो। एक बिल्ली बनाओ। गाना बजाओ।",
}


def model_for(lang: str):
    return WHISPER if lang == "en" else WHISPER_MORE


class Transcriber:
    def __init__(self, lang: str = "en", threads: int = 4) -> None:
        if not (model_for(lang) / "model.bin").exists():
            raise FileNotFoundError("the speech model is not installed")
        from faster_whisper import WhisperModel

        self.lang = lang
        self.model = WhisperModel(
            str(model_for(lang)), device="cpu", compute_type="int8", cpu_threads=threads
        )
        self._lock = threading.Lock()

    def __call__(self, audio: np.ndarray, quick: bool = False) -> str:
        with self._lock:
            parts, _ = self.model.transcribe(
                audio,
                language=self.lang,
                beam_size=1 if quick or self.lang != "en" else 3,
                temperature=0.0,
                initial_prompt=PROMPTS[self.lang],
                condition_on_previous_text=False,
                without_timestamps=True,
                vad_filter=False,
            )
            # Whisper invents words in silence. Drop parts it calls mostly non-speech.
            return " ".join(
                p.text.strip() for p in parts if p.no_speech_prob < 0.6 or p.avg_logprob > -0.5
            ).strip()


class Listener:
    """Splits sound into utterances and passes on their text."""

    def __init__(self, latch: StopLatch, on_text, transcribe=None) -> None:
        self.latch, self.on_text = latch, on_text
        self._make = transcribe or Transcriber
        self.transcribe, self.lang, self._loaded = None, "en", None
        self.status, self.level, self.last_text, self.last_ms = "off", 0.0, "", 0.0
        self.on_fault = None  # optional: called when the microphone fails
        self._run, self._loading = threading.Event(), threading.Lock()
        self._reset()

    def _reset(self) -> None:
        self.noise, self._speech, self._pre = 0.005, [], []
        self._quiet, self._since_peek, self._loud = 0.0, 0.0, 0

    # ---- sound in, text out (also used directly by the tests) ----
    def feed(self, block: np.ndarray) -> None:
        dt = len(block) / RATE
        self.level = float(np.sqrt(np.mean(block**2)))
        loud = self.level > max(0.004, 3.5 * self.noise)
        if not self._speech:
            self._pre = (self._pre + [block])[-10:]  # keep 0.3 s before the first sound
            self._loud = self._loud + 1 if loud else 0
            if not loud:
                self.noise = 0.95 * self.noise + 0.05 * self.level
            if self._loud >= 3:
                self._speech, self._pre, self._quiet, self._since_peek = self._pre, [], 0.0, 0.0
            return
        self._speech.append(block)
        self._quiet = 0.0 if loud else self._quiet + dt
        self._since_peek += dt
        if self._quiet >= END_SILENCE or len(self._speech) * dt >= MAX_LEN:
            audio, self._speech, self._loud = np.concatenate(self._speech), [], 0
            self._finish(audio)
        elif self._since_peek >= PEEK_EVERY:
            self._since_peek = 0.0
            recent = np.concatenate(self._speech)[-2 * RATE :]
            text = self.transcribe(recent, True)
            if is_stop(text):
                self._stop(text)

    def _stop(self, text: str) -> None:
        self.latch.trigger("voice", f"heard: {text[:40]}")
        self.last_text = text

    def _finish(self, audio: np.ndarray) -> None:
        t0 = time.perf_counter()
        text = self.transcribe(audio, False)
        self.last_ms = (time.perf_counter() - t0) * 1000
        if not any(c.isalpha() for c in text):
            return
        self.last_text = text
        if is_stop(text):
            self._stop(text)  # first, before anything else runs
        self.on_text(text)

    # ---- microphone ----
    def start(self) -> None:
        if self._run.is_set():
            return
        # A run of its own, so a quick off and on cannot leave two of them listening
        self._run = run = threading.Event()
        run.set()
        self.status = "starting"
        threading.Thread(target=self._loop, args=(run,), name="voice", daemon=True).start()

    def stop(self) -> None:
        self._run.clear()
        self.status, self.level = "off", 0.0

    def _load(self) -> None:
        with self._loading:
            lang = self.lang
            if self.transcribe is None or lang != self._loaded:
                self.transcribe, self._loaded = self._make(lang), lang

    def _loop(self, run: threading.Event) -> None:
        try:
            self._listen(run)
        except Exception as e:
            self._fault(run, str(e))
        if self._run is run and not self.status.startswith("fault"):
            self.status, self.level = "off", 0.0

    def _fault(self, run: threading.Event, why: str) -> None:
        if run.is_set():  # a microphone that nobody wants any more is no fault
            run.clear()
            self.status, self.level = f"fault: {why}", 0.0
            if self.on_fault:
                self.on_fault()

    def _listen(self, run: threading.Event) -> None:
        import sounddevice as sd

        blocks: queue.Queue = queue.Queue()
        self._load()
        self._reset()
        if not run.is_set():  # switched off while the model was loading
            return
        with sd.InputStream(
            samplerate=RATE,
            channels=1,
            dtype="float32",
            blocksize=BLOCK,
            callback=lambda data, *_: blocks.put(data[:, 0].copy()),
        ):
            self.status, last = "listening", time.monotonic()
            while run.is_set():
                # The old model keeps its place until the new one is ready
                if self.lang != self._loaded:
                    self._load()
                    last = time.monotonic()
                try:
                    self.feed(blocks.get(timeout=0.2))
                    last = time.monotonic()
                except queue.Empty:
                    # A quiet room still sends sound data. A lost microphone sends none.
                    # Say so before closing it, because closing a dead one can hang.
                    if time.monotonic() - last > GONE:
                        self._fault(run, "the microphone stopped sending sound")
