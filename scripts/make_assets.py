"""Turns the downloaded photos and models into small files for the 3D view.

    python -I scripts/make_assets.py <folder with the downloads>

Only needed when the pictures should change: the finished files are part of the
project (safe_arm/web/assets). Everything comes from Poly Haven (CC0) and NASA
(public domain); safe_arm/web/assets/CREDITS.md lists each source.

room_<scene>.jpg    the room, a full 360 degree photo
light_<scene>.jpg   the light of the same room for reflections, 8 bits per colour on a
                    logarithmic scale, because lamps are thousands of times brighter than walls
<surface>_c|n|r.jpg colour, relief and roughness of a surface
<prop>.bin          a model: a small JSON header, then positions, normals, texture places, triangles
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).resolve().parents[1] / "safe_arm" / "web" / "assets"
ROOMS = dict(
    theatre="hospital_room",
    studio="art_studio",
    music="music_hall_01",
    cafe="comfy_cafe",
    tower="lythwood_lounge",
    sushi="warm_restaurant_night",
    lab="vintage_measuring_lab",
)
SURFACES = {
    s: "cnr"
    for s in (
        "scuba_suede",
        "oak_veneer_01",
        "wood_table_worn",
        "rosewood_veneer1",
        "rock_face_03",
        "dark_rock",
        "blue_metal_plate",
        # Colour, relief, roughness
        "american_walnut_veneer",
    )
} | dict(rock_boulder_cracked="n", rough_linen="n")
PROPS = (
    "Lantern_01",
    "Ukulele_01",
    "brass_goblets",
    "carrot_cake",
    "chemistry_set",
    "croissant",
    "desk_lamp_arm_01",
    "marble_bust_01",
    "medical_box",
    "potted_plant_04",
    "spray_paint_bottles",
    "stationery_supplies",
    "tea_set_01",
    "treasure_chest",
    "vintage_microscope",
    "wooden_bowl_01",
)
LOG_K = 40.0


def save(name: str, picture: np.ndarray, quality: int) -> None:
    cv2.imwrite(
        str(OUT / name),
        picture,
        [
            cv2.IMWRITE_JPEG_QUALITY,
            quality,
            cv2.IMWRITE_JPEG_OPTIMIZE,
            1,
            cv2.IMWRITE_JPEG_PROGRESSIVE,
            1,
        ],
    )


def shrink(p: np.ndarray, w: int, h: int) -> np.ndarray:
    return cv2.resize(p, (w, h), interpolation=cv2.INTER_AREA)


def rooms(src: Path) -> dict:
    out = {}
    for key, slug in ROOMS.items():
        light = shrink(
            cv2.imread(str(src / "hdri" / f"{slug}_1k.hdr"), cv2.IMREAD_UNCHANGED), 1024, 512
        )
        # Every room is equally bright on average
        light /= max(1e-6, float((light @ np.array([0.0722, 0.7152, 0.2126], np.float32)).mean()))
        top = float(min(light.max(), 400.0))
        code = np.log1p(np.minimum(light, top) * LOG_K) / np.log1p(top * LOG_K)
        save(f"light_{key}.jpg", np.round(code * 255).astype(np.uint8), 92)
        photo = src / "hdri" / f"{slug}.jpg"
        if photo.exists():
            view = cv2.imread(str(photo))
        # Only the light measurement exists: make the photo from it
        else:
            hdr = cv2.imread(str(src / "hdri" / f"{slug}_4k.hdr"), cv2.IMREAD_UNCHANGED)
            hdr *= 0.42 / float(np.percentile(hdr.mean(2), 82))
            view = np.round(np.clip(hdr / (1 + hdr) * 1.25, 0, 1) ** (1 / 2.2) * 255).astype(
                np.uint8
            )
        save(f"room_{key}.jpg", shrink(view, 4096, 2048), 80)
        out[key] = dict(top=round(top, 3))
    return out


def surfaces(src: Path) -> None:
    for s, wanted in SURFACES.items():
        for name, short, size, q in (
            ("Diffuse", "c", 1024, 84),
            ("nor_gl", "n", 1024, 84),
            ("Rough", "r", 512, 80),
        ):
            if short in wanted:
                save(
                    f"{s}_{short}.jpg",
                    shrink(cv2.imread(str(src / "tex" / f"{s}_{name}.jpg")), size, size),
                    q,
                )


# ---------------------------------------------------------------- models
KIND = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}
WIDTH = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)


def accessor(g: dict, data: bytes, i: int) -> np.ndarray:
    a = g["accessors"][i]
    v, t, n = (
        g["bufferViews"][a["bufferView"]],
        np.dtype(KIND[a["componentType"]]),
        WIDTH[a["type"]],
    )
    start, step = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get(
        "byteStride", t.itemsize * n
    )
    rows = np.lib.stride_tricks.as_strided(
        np.frombuffer(data, np.uint8, offset=start, count=step * (a["count"] - 1) + t.itemsize * n),
        (a["count"], t.itemsize * n),
        (step, 1),
    )
    return np.ascontiguousarray(rows).view(t).reshape(a["count"], n)


def matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.array(node["matrix"], float).reshape(4, 4).T
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    m = np.eye(4)
    m[:3, :3] = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    ) * np.array(node.get("scale", (1, 1, 1)))
    m[:3, 3] = node.get("translation", (0, 0, 0))
    return m


UP = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)  # glTF has y upwards, this project z


def prop(src: Path, name: str) -> None:
    folder = src / "props" / name
    g = json.loads((folder / f"{name}.gltf").read_text("utf-8"))
    data = (folder / g["buffers"][0]["uri"]).read_bytes()
    found: dict[int, list] = {}

    def walk(i: int, m: np.ndarray) -> None:
        node = g["nodes"][i]
        m = m @ matrix(node)
        if "mesh" in node:
            for p in g["meshes"][node["mesh"]]["primitives"]:
                at = p["attributes"]
                pos = accessor(g, data, at["POSITION"]).astype(float) @ m[:3, :3].T + m[:3, 3]
                nor = accessor(g, data, at["NORMAL"]).astype(float) @ np.linalg.inv(m[:3, :3])
                found.setdefault(p.get("material", 0), []).append(
                    (
                        node.get("name", str(i)),
                        pos @ UP.T,
                        nor @ UP.T,
                        accessor(g, data, at["TEXCOORD_0"]).astype(float),
                        accessor(g, data, p["indices"]).astype(np.uint32).ravel(),
                    )
                )
        for c in node.get("children", ()):
            walk(c, m)

    for i in g["scenes"][g.get("scene", 0)]["nodes"]:
        walk(i, np.eye(4))
    every = np.concatenate([p[1] for parts in found.values() for p in parts])
    # Stands on z = 0, centred
    middle = np.array([*(every[:, :2].min(0) + every[:, :2].max(0)) / 2, every[:, 2].min()])
    head, blob, saved = [], b"", {}
    for mat, parts in found.items():
        m = g["materials"][mat]
        pos, nor, uv, idx, pieces, base, first = [], [], [], [], [], 0, 0
        for label, a, b, c, d in parts:
            pos.append(a - middle), nor.append(b), uv.append(c), idx.append(d + base)
            pieces.append([label, first, len(d)])
            base, first = base + len(a), first + len(d)
        pos, nor, uv, idx = (np.concatenate(v) for v in (pos, nor, uv, idx))
        lo, span = pos.min(0), np.maximum(np.ptp(pos, 0), 1e-6)
        nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
        ulo, uspan = uv.min(0), np.maximum(np.ptp(uv, 0), 1e-6)
        uv = np.stack([uv[:, 0], 1 - uv[:, 1]], 1)
        ulo = uv.min(0)
        wide = len(pos) > 65535
        chunks = [
            np.round((pos - lo) / span * 65535).astype("<u2"),
            np.round(nor * 127).astype(np.int8),
            np.round((uv - ulo) / uspan * 65535).astype("<u2"),
            idx.astype("<u4" if wide else "<u2"),
        ]
        # The graphics card wants blocks of 4 bytes
        chunks[0] = np.pad(chunks[0], ((0, 0), (0, 1)))
        chunks[1] = np.pad(chunks[1], ((0, 0), (0, 1)))
        spots = []
        for c in chunks:
            blob += b"\0" * (-len(blob) % 4)
            spots.append(len(blob))
            blob += c.tobytes()
        pbr, maps = m.get("pbrMetallicRoughness", {}), {}
        for short, tex, size, q in (
            (
                "c",
                pbr.get("baseColorTexture"),
                1024 if name in ("medical_box", "carrot_cake", "croissant") else 512,
                84,
            ),
            ("n", m.get("normalTexture"), 512, 84),
            ("a", pbr.get("metallicRoughnessTexture"), 512, 80),
        ):
            if tex:
                uri = g["images"][g["textures"][tex["index"]]["source"]]["uri"]
                if uri not in saved:
                    saved[uri] = f"{name}{len(saved)}_{short}.jpg"
                    save(saved[uri], shrink(cv2.imread(str(folder / uri)), size, size), q)
                maps[short] = saved[uri]
        head.append(
            dict(
                name=m["name"],
                blend=m.get("alphaMode") == "BLEND",
                maps=maps,
                color=pbr.get("baseColorFactor", [1, 1, 1, 1]),
                vertices=len(pos),
                indices=len(idx),
                wide=wide,
                lo=lo.round(6).tolist(),
                span=span.round(6).tolist(),
                ulo=ulo.round(6).tolist(),
                uspan=uspan.round(6).tolist(),
                at=spots,
                pieces=pieces,
            )
        )
    text = json.dumps(head, separators=(",", ":")).encode()
    text += b" " * (-(len(text) + 4) % 4)
    (OUT / f"{name}.bin").write_bytes(struct.pack("<I", len(text)) + text + blob)
    print(
        f"{name}: {sum(h['indices'] for h in head) // 3} triangles, {[p[0] for h in head for p in h['pieces']][:12]}"
    )


def main() -> None:
    src = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    info = rooms(src)
    surfaces(src)
    for p in PROPS:
        prop(src, p)
    earth = src.parent / "dl_earth" / "earth.jpg"
    save("earth.jpg", shrink(cv2.imread(str(earth)), 4096, 2048), 82)
    (OUT / "rooms.json").write_text(json.dumps(dict(k=LOG_K, rooms=info)), "utf-8")
    print(
        f"{sum(f.stat().st_size for f in OUT.iterdir()) / 1e6:.1f} MB in {len(list(OUT.iterdir()))} files"
    )


if __name__ == "__main__":
    main()
