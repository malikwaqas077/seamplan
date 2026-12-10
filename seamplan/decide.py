"""Check a vision reading against the IFC weld and an illustrative WPS table."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_wps(path: Path | None = None) -> dict:
    raw = yaml.safe_load((path or ROOT / "data" / "wps.yaml").read_text(encoding="utf-8"))
    by_type = {row["weld_type"]: row for row in raw["procedures"]}
    return {"by_type": by_type, "setup_min": float(raw["setup_min"])}


def decide_weld(weld: dict, pred_type: str, pred_gap_mm: float, wps: dict) -> dict:
    """PLAN when the photo prep matches the IFC weld and the gap sits in the window."""
    intended = weld["weld_type"]
    procedure = wps["by_type"].get(intended)
    reasons = []
    if pred_type != intended:
        reasons.append(f"photo shows {pred_type}, the IFC weld is {intended}")
    if procedure is None:
        reasons.append(f"no illustrative procedure for {intended}")
        gap_ok = False
        wps_id = ""
        travel = 0.0
    else:
        wps_id = procedure["id"]
        travel = float(procedure["travel_mm_per_min"])
        lo, hi = float(procedure["gap_min_mm"]), float(procedure["gap_max_mm"])
        gap_ok = lo <= pred_gap_mm <= hi
        if not gap_ok:
            reasons.append(
                f"gap {pred_gap_mm:.1f} mm is outside {wps_id} ({lo:.1f} to {hi:.1f} mm)"
            )
    if reasons:
        return {
            "decision": "HOLD",
            "wps_id": wps_id,
            "reason": "; ".join(reasons),
            "minutes": 0.0,
        }
    minutes = weld["length_mm"] / travel + wps["setup_min"]
    return {
        "decision": "PLAN",
        "wps_id": wps_id,
        "reason": f"fit-up matches {wps_id} (gap {pred_gap_mm:.1f} mm, {intended})",
        "minutes": round(minutes, 1),
    }


def sequence(rows: list[dict]) -> list[dict]:
    """Longer ready welds first. Holds stay off the sequence."""
    ready = sorted(
        [r for r in rows if r["decision"] == "PLAN"],
        key=lambda r: -r["length_mm"],
    )
    order = {r["weld_id"]: i + 1 for i, r in enumerate(ready)}
    out = []
    for row in rows:
        item = dict(row)
        item["sequence"] = order.get(row["weld_id"])
        out.append(item)
    return out
