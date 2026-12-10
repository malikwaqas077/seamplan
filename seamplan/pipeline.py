"""IFC in, fit-up image in, fabrication card out."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from seamplan.decide import decide_weld, load_wps, sequence
from seamplan.ifc import read_ifc
from seamplan.vision import VisionModel, rule_read


def assess_package(
    ifc_path: Path,
    image_paths: dict[str, Path],
    model: VisionModel,
    truth: dict[str, dict] | None = None,
    wps: dict | None = None,
) -> dict:
    wps = wps or load_wps()
    parsed = read_ifc(ifc_path)
    rows = []
    for weld in parsed["welds"]:
        image = np.array(Image.open(image_paths[weld["weld_id"]]).convert("RGB"))
        rule = rule_read(image)
        pred = model.predict(image)
        chosen_type, chosen_gap, source = pred["joint_type"], pred["gap_mm"], "model"
        # The caller may override the source after scoring a batch. Default is the model.
        decision = decide_weld(weld, chosen_type, chosen_gap, wps)
        rule_decision = decide_weld(weld, rule["joint_type"], rule["gap_mm"], wps)
        row = {
            **weld,
            "image": str(image_paths[weld["weld_id"]]),
            "pred_type": pred["joint_type"],
            "pred_gap_mm": round(pred["gap_mm"], 2),
            "type_confidence": round(pred["type_confidence"], 3),
            "rule_type": rule["joint_type"],
            "rule_gap_mm": round(rule["gap_mm"], 2),
            "model_decision": decision["decision"],
            "model_reason": decision["reason"],
            "model_minutes": decision["minutes"],
            "rule_decision": rule_decision["decision"],
            "rule_reason": rule_decision["reason"],
            "rule_minutes": rule_decision["minutes"],
            "reader": source,
        }
        if truth and weld["weld_id"] in truth:
            row["truth_type"] = truth[weld["weld_id"]]["joint_type"]
            row["truth_gap_mm"] = truth[weld["weld_id"]]["gap_mm"]
            oracle = decide_weld(
                weld,
                row["truth_type"],
                row["truth_gap_mm"],
                wps,
            )
            row["oracle_decision"] = oracle["decision"]
        rows.append(row)
    return {"id": parsed["id"], "title": parsed["title"], "welds": rows}


def apply_reader(package: dict, reader: str) -> dict:
    """Copy the chosen reader's decision onto the fields the dashboard shows."""
    rows = []
    for weld in package["welds"]:
        row = dict(weld)
        if reader == "rule":
            row["decision"] = weld["rule_decision"]
            row["reason"] = weld["rule_reason"]
            row["minutes"] = weld["rule_minutes"]
            row["shown_type"] = weld["rule_type"]
            row["shown_gap_mm"] = weld["rule_gap_mm"]
        else:
            row["decision"] = weld["model_decision"]
            row["reason"] = weld["model_reason"]
            row["minutes"] = weld["model_minutes"]
            row["shown_type"] = weld["pred_type"]
            row["shown_gap_mm"] = weld["pred_gap_mm"]
        row["reader"] = reader
        rows.append(row)
    rows = sequence(rows)
    ready = [r for r in rows if r["decision"] == "PLAN"]
    package = dict(package)
    package["welds"] = rows
    package["minutes_ready"] = round(sum(r["minutes"] for r in ready), 1)
    package["n_plan"] = len(ready)
    package["n_hold"] = sum(1 for r in rows if r["decision"] == "HOLD")
    return package
