"""Synthetic fabrication packages. Photographs are drawn, not taken in a bay."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from seamplan.ifc import write_ifc
from seamplan.vision import TYPES, render

TITLES = (
    ("Substation gantry", "EXC3"),
    ("Access platform", "EXC2"),
    ("Hopper support", "EXC3"),
    ("Pipe bridge", "EXC2"),
    ("Temporary prop frame", "EXC2"),
    ("Modular tower leg", "EXC3"),
    ("Truss panel", "EXC2"),
    ("Duct support", "EXC3"),
)

MEMBERS = (
    ("UB-305x165", "beam", "Universal beam"),
    ("UC-203x203", "beam", "Universal column"),
    ("PFC-200", "beam", "Channel"),
    ("SHS-150", "beam", "Square hollow section"),
    ("PL-12", "plate", "12 mm gusset"),
    ("PL-10", "plate", "10 mm end plate"),
    ("PL-15", "plate", "15 mm stiffener"),
)


def _other(joint: str, rng: np.random.Generator) -> str:
    choices = [t for t in TYPES if t != joint]
    return str(rng.choice(choices))


def package_spec(index: int, rng: np.random.Generator, n_welds: int = 5) -> dict:
    title, exc = TITLES[index % len(TITLES)]
    members = []
    for n, (mid, kind, name) in enumerate(MEMBERS):
        if n < 4 or rng.random() < 0.7:
            members.append({"id": mid, "kind": kind, "name": name})
    welds = []
    # Package 0 is the walkthrough: two ready welds, one prep clash, one gap hold.
    if index == 0:
        scripted = [
            ("W-01", "fillet", "fillet", 1.2, 920, "UB-305x165", "PL-12"),
            ("W-02", "fillet", "square_butt", 1.1, 640, "UB-305x165", "PL-10"),
            ("W-03", "fillet", "fillet", 3.4, 480, "UC-203x203", "PL-15"),
            ("W-04", "single_v", "single_v", 2.2, 1100, "SHS-150", "PL-12"),
        ]
        for weld_id, ifc_type, photo_type, gap, length, a, b in scripted:
            welds.append(_weld(weld_id, ifc_type, photo_type, gap, length, a, b, exc))
    else:
        for n in range(n_welds):
            ifc_type = str(rng.choice(TYPES))
            photo_type = ifc_type
            gap = float(rng.uniform(0.8, 2.0 if ifc_type == "fillet" else 3.2))
            if rng.random() < 0.18:
                photo_type = _other(ifc_type, rng)
            elif rng.random() < 0.18:
                gap = float(rng.uniform(3.3, 5.0))
            a, b = "UB-305x165", str(rng.choice(["PL-12", "PL-10", "PL-15", "PFC-200"]))
            length = float(int(rng.uniform(280, 1400) / 10) * 10)
            welds.append(
                _weld(f"W-{n+1:02d}", ifc_type, photo_type, round(gap, 2), length, a, b, exc)
            )
    return {
        "id": f"PSS-SYN-{index+1:03d}",
        "title": f"Synthetic {title.lower()}",
        "execution_class": exc,
        "members": members if index else [
            {"id": m[0], "kind": m[1], "name": m[2]} for m in MEMBERS[:6]
        ],
        "welds": welds,
    }


def _weld(weld_id, ifc_type, photo_type, gap, length, member_a, member_b, exc) -> dict:
    wps = {"fillet": "WPS-FIL-6", "square_butt": "WPS-BUTT-SQ", "single_v": "WPS-BUTT-V"}[ifc_type]
    leg = 6.0 if ifc_type == "fillet" else 0.0
    return {
        "weld_id": weld_id,
        "weld_type": ifc_type,
        "photo_type": photo_type,
        "photo_gap_mm": float(gap),
        "length_mm": float(length),
        "leg_mm": leg,
        "design_gap_mm": 1.0 if ifc_type == "fillet" else 2.0,
        "member_a": member_a,
        "member_b": member_b,
        "execution_class": exc,
        "wps_id": wps,
    }


def write_package(spec: dict, ifc_dir: Path, image_dir: Path, rng: np.random.Generator) -> dict:
    ifc_path = ifc_dir / f"{spec['id']}.ifc"
    public = {
        "id": spec["id"],
        "title": spec["title"],
        "members": spec["members"],
        "welds": [{k: v for k, v in w.items() if k not in ("photo_type", "photo_gap_mm")} for w in spec["welds"]],
    }
    write_ifc(public, ifc_path)
    images = {}
    truth = {}
    for weld in spec["welds"]:
        image = render(weld["photo_type"], weld["photo_gap_mm"], rng)
        rel = Path("data") / "images" / f"{spec['id']}_{weld['weld_id']}.png"
        dest = image_dir / rel.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(image).save(dest)
        images[weld["weld_id"]] = rel.as_posix()
        truth[weld["weld_id"]] = {
            "joint_type": weld["photo_type"],
            "gap_mm": weld["photo_gap_mm"],
        }
    return {"ifc": ifc_path, "images": images, "truth": truth}


def training_set(n: int, rng: np.random.Generator) -> tuple[list, list[str], list[float]]:
    images, types, gaps = [], [], []
    for i in range(n):
        joint = TYPES[i % len(TYPES)]
        gap = float(rng.uniform(0.8, 4.5))
        images.append(render(joint, gap, rng))
        types.append(joint)
        gaps.append(gap)
    return images, types, gaps
