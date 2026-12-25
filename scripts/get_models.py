"""Downloads the free models, checks each file, and prepares the language model.

    python scripts/get_models.py            # everything
    python scripts/get_models.py speech hand   # only some of them
    python scripts/get_models.py world         # speech in French, Spanish and Hindi (486 MB)

Files come from the publishers' own pages at a fixed revision. Large files are
checked against the SHA-256 published there. The language model is converted to
8-bit for CTranslate2, one weight at a time, so it needs neither PyTorch nor
much memory. The 3.1 GB original is deleted afterwards.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.config import MODEL_DIR

HF = "https://huggingface.co"
QWEN = f"{HF}/Qwen/Qwen2.5-1.5B-Instruct/resolve/989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
WHISPER = f"{HF}/Systran/faster-whisper-base.en/resolve/3d3d5dee26484f91867d81cb899cfcf72b96be6c"
WORLD = f"{HF}/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120"
HAND = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"


def fetch(url: str, dest: Path, sha256: str | None = None) -> Path:
    if dest.exists():
        print(f"have {dest.name}", flush=True)
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    digest = hashlib.sha256()
    done = part.stat().st_size if part.exists() else 0
    if done:
        with part.open("rb") as f:
            while chunk := f.read(1 << 22):
                digest.update(chunk)
    ask = urllib.request.Request(url, headers={"Range": f"bytes={done}-"} if done else {})
    with urllib.request.urlopen(ask, timeout=60) as r:
        if done and r.status != 206:  # server ignored the resume request
            digest, done = hashlib.sha256(), 0
        total, mark = done + int(r.headers.get("Content-Length") or 0), done
        with part.open("ab" if done else "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if done - mark > 250e6:
                    mark = done
                    print(f"  {dest.name}: {done/1e6:.0f} / {total/1e6:.0f} MB", flush=True)
    if done < total:
        raise RuntimeError(f"{dest.name}: the connection broke off. Start again to go on from here")
    if sha256 and digest.hexdigest() != sha256:
        part.unlink()
        raise RuntimeError(f"{dest.name}: checksum mismatch, file removed")
    part.rename(dest)
    print(f"got {dest.name}  sha256={digest.hexdigest()[:16]}", flush=True)
    return dest


def read_safetensors(path: Path):
    """Returns a function that reads one bfloat16 tensor as float32."""
    with path.open("rb") as f:
        size = int.from_bytes(f.read(8), "little")
        header = json.loads(f.read(size))
    header.pop("__metadata__", None)

    def get(name: str) -> np.ndarray:
        info = header[name]
        if info["dtype"] != "BF16":
            raise ValueError(f"{name}: expected BF16, got {info['dtype']}")
        start, end = info["data_offsets"]
        raw = np.fromfile(path, dtype="<u2", count=(end - start) // 2, offset=8 + size + start)
        return (raw.astype(np.uint32) << 16).view(np.float32).reshape(info["shape"])

    return get, header


def quantize(w: np.ndarray):
    """The same per-row 8-bit scheme that CTranslate2's own converter uses."""
    amax = np.abs(w).max(axis=1)
    amax[amax == 0] = 127.0
    scale = (127.0 / amax).astype(np.float32)
    return np.rint(w * scale[:, None]).astype(np.int8), scale


def convert(src: Path, out: Path) -> None:
    from ctranslate2.specs import common_spec, transformer_spec

    cfg = json.loads((src / "config.json").read_text("utf-8"))
    get, header = read_safetensors(src / "model.safetensors")
    unused = set(header)

    def take(name):
        unused.discard(name)
        return get(name)

    spec = transformer_spec.TransformerDecoderModelSpec.from_config(
        cfg["num_hidden_layers"],
        cfg["num_attention_heads"],
        activation=common_spec.Activation.SWISH,
        pre_norm=True,
        ffn_glu=True,
        rms_norm=True,
        rotary_dim=0,
        rotary_interleave=False,
        rotary_base=cfg["rope_theta"],
        num_heads_kv=cfg["num_key_value_heads"],
    )

    def linear(target, names, bias=False):
        w = np.concatenate([take(f"{n}.weight") for n in names])
        target.weight, target.weight_scale = quantize(w)
        if bias:
            target.bias = np.concatenate([take(f"{n}.bias") for n in names])

    dec = spec.decoder
    dec.scale_embeddings = False
    dec.embeddings.weight, dec.embeddings.weight_scale = quantize(take("model.embed_tokens.weight"))
    dec.projection.weight, dec.projection.weight_scale = (
        dec.embeddings.weight,
        dec.embeddings.weight_scale,
    )
    if not cfg["tie_word_embeddings"]:
        linear(dec.projection, ["lm_head"])
    dec.layer_norm.gamma = take("model.norm.weight")
    for i, layer in enumerate(dec.layer):
        p = f"model.layers.{i}"
        layer.self_attention.layer_norm.gamma = take(f"{p}.input_layernorm.weight")
        layer.ffn.layer_norm.gamma = take(f"{p}.post_attention_layernorm.weight")
        linear(
            layer.self_attention.linear[0], [f"{p}.self_attn.{k}_proj" for k in "qkv"], bias=True
        )
        linear(layer.self_attention.linear[1], [f"{p}.self_attn.o_proj"])
        linear(layer.ffn.linear_0, [f"{p}.mlp.gate_proj"])
        linear(layer.ffn.linear_0_noact, [f"{p}.mlp.up_proj"])
        linear(layer.ffn.linear_1, [f"{p}.mlp.down_proj"])
    if unused:
        raise RuntimeError(f"weights left unused, conversion would be wrong: {sorted(unused)[:5]}")

    tok = json.loads((src / "tokenizer.json").read_text("utf-8"))
    vocab = dict(tok["model"]["vocab"]) | {t["content"]: t["id"] for t in tok["added_tokens"]}
    tokens = [f"<extra_id_{i}>" for i in range(cfg["vocab_size"])]
    for t, i in vocab.items():
        tokens[i] = t
    spec.register_vocabulary(tokens)
    spec.config.bos_token = "<|endoftext|>"
    spec.config.eos_token = "<|im_end|>"
    spec.config.unk_token = ""
    spec.config.layer_norm_epsilon = cfg["rms_norm_eps"]
    spec.validate()
    spec.optimize(quantization=None)
    out.mkdir(parents=True, exist_ok=True)
    spec.save(str(out))
    (out / "tokenizer.json").write_bytes((src / "tokenizer.json").read_bytes())


def main(which: list[str]) -> None:
    if "hand" in which:
        fetch(HAND, MODEL_DIR / "hand_landmarker.task")
    if "speech" in which:
        d = MODEL_DIR / "whisper-base.en"
        for f in ("config.json", "tokenizer.json", "vocabulary.txt"):
            fetch(f"{WHISPER}/{f}", d / f)
        fetch(
            f"{WHISPER}/model.bin",
            d / "model.bin",
            "2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef",
        )
    if "world" in which:
        d = MODEL_DIR / "whisper-small"
        for f in ("config.json", "tokenizer.json", "vocabulary.txt"):
            fetch(f"{WORLD}/{f}", d / f)
        fetch(
            f"{WORLD}/model.bin",
            d / "model.bin",
            "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
        )
    if "language" in which:
        out = MODEL_DIR / "qwen2.5-1.5b-int8"
        if (out / "tokenizer.json").exists():
            print("have qwen2.5-1.5b-int8")
            return
        src = MODEL_DIR / "qwen-original"
        for f in ("config.json", "tokenizer.json", "LICENSE"):
            fetch(f"{QWEN}/{f}", src / f)
        weights = fetch(
            f"{QWEN}/model.safetensors",
            src / "model.safetensors",
            "dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee",
        )
        print("converting to 8-bit ...", flush=True)
        convert(src, out)
        weights.unlink()
        print("language model ready", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["hand", "speech", "world", "language"])
