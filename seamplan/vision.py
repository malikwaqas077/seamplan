"""Fit-up images are drawn. A rule and a small model both read them."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LinearRegression, LogisticRegression

PX_PER_MM = 4.0
H, W = 240, 360
TYPES = ("fillet", "square_butt", "single_v")


def render(joint_type: str, gap_mm: float, rng: np.random.Generator) -> np.ndarray:
    if joint_type not in TYPES:
        raise ValueError(joint_type)
    im = np.full((H, W, 3), 92, np.uint8)
    plate = 176
    gap_px = max(2, int(round(gap_mm * PX_PER_MM)))
    cx = W // 2 + int(rng.integers(-4, 5))
    left = cx - gap_px // 2
    right = left + gap_px

    if joint_type == "fillet":
        im[:, :left] = plate
        im[H // 2 :, right:] = plate
        im[:, left:right] = 16
    elif joint_type == "square_butt":
        im[:, :left] = plate
        im[:, right:] = plate
        im[:, left:right] = 16
    else:
        for y in range(H):
            flare = int((H - 1 - y) / H * 16)
            a = max(0, left - flare)
            b = min(W, right + flare)
            im[y, :] = plate
            im[y, a:b] = 16

    scale = float(rng.uniform(0.94, 1.06))
    noise = rng.normal(0, 5.0, im.shape)
    im = np.clip(im.astype(np.float32) * scale + noise, 0, 255).astype(np.uint8)
    return im


def _gap_width(gray: np.ndarray, y0: int, y1: int, thresh: float = 55.0) -> float:
    dark = (gray[y0:y1] < thresh).mean(axis=0) > 0.65
    best = run = 0
    for value in dark:
        if value:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return float(best)


def features(image: np.ndarray) -> np.ndarray:
    gray = image.mean(axis=2)
    # Root band sits at the bottom, where the single-V groove has closed up.
    root = _gap_width(gray, H - 14, H - 3)
    top = _gap_width(gray, 8, 36)
    tr = float(gray[: H // 2, 230:].mean())
    br = float(gray[H // 2 :, 230:].mean())
    return np.array([root, top, top - root, br - tr, br, tr], dtype=np.float64)


def rule_read(image: np.ndarray) -> dict:
    feat = features(image)
    root, _top, flare, corner, _br, _tr = feat
    if corner > 40:
        joint = "fillet"
    elif flare > 12:
        joint = "single_v"
    else:
        joint = "square_butt"
    return {"joint_type": joint, "gap_mm": root / PX_PER_MM, "features": feat}


@dataclass
class VisionModel:
    clf: LogisticRegression
    reg: LinearRegression
    classes_: tuple[str, ...]

    def predict(self, image: np.ndarray) -> dict:
        feat = features(image).reshape(1, -1)
        proba = self.clf.predict_proba(feat)[0]
        idx = int(np.argmax(proba))
        label = self.classes_[idx]
        gap = float(self.reg.predict(feat[:, :1])[0])
        return {
            "joint_type": label,
            "gap_mm": max(0.0, gap),
            "type_confidence": float(proba[idx]),
        }


def fit(images: list[np.ndarray], types: list[str], gaps: list[float]) -> VisionModel:
    x = np.vstack([features(im) for im in images])
    clf = LogisticRegression(max_iter=400)
    clf.fit(x, types)
    reg = LinearRegression()
    reg.fit(x[:, :1], gaps)
    classes = tuple(clf.classes_)
    return VisionModel(clf=clf, reg=reg, classes_=classes)
