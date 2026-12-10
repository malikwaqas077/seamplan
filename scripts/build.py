"""Generate synthetic packages, train the fit-up reader, write results/metrics.json."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from seamplan.pipeline import apply_reader, assess_package  # noqa: E402
from seamplan.synth import package_spec, training_set, write_package  # noqa: E402
from seamplan.vision import fit  # noqa: E402


def _score(packages: list[dict], reader: str) -> dict:
    n = type_ok = decision_ok = 0
    gap_err = 0.0
    for package in packages:
        for weld in package["welds"]:
            n += 1
            if reader == "rule":
                pred_type, pred_gap, decision = weld["rule_type"], weld["rule_gap_mm"], weld["rule_decision"]
            else:
                pred_type, pred_gap, decision = weld["pred_type"], weld["pred_gap_mm"], weld["model_decision"]
            type_ok += int(pred_type == weld["truth_type"])
            gap_err += abs(pred_gap - weld["truth_gap_mm"])
            decision_ok += int(decision == weld["oracle_decision"])
    return {
        "n": n,
        "type_accuracy_pct": round(100 * type_ok / n, 1),
        "gap_mae_mm": round(gap_err / n, 2),
        "decision_agreement_pct": round(100 * decision_ok / n, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true", help="8 packages, for CI")
    args = parser.parse_args()
    n_packages = 8 if args.fast else 24
    rng = np.random.default_rng(3401)
    ifc_dir = ROOT / "data" / "ifc"
    image_dir = ROOT / "data" / "images"
    ifc_dir.mkdir(parents=True, exist_ok=True)
    image_dir.mkdir(parents=True, exist_ok=True)

    images, types, gaps = training_set(300 if not args.fast else 90, rng)
    model = fit(images, types, gaps)

    raw_packages = []
    for index in range(n_packages):
        spec = package_spec(index, rng)
        written = write_package(spec, ifc_dir, image_dir, rng)
        assessed = assess_package(
            written["ifc"],
            {k: ROOT / v for k, v in written["images"].items()},
            model,
            written["truth"],
        )
        for weld in assessed["welds"]:
            weld["image"] = written["images"][weld["weld_id"]]
        raw_packages.append(assessed)

    rule_m = _score(raw_packages, "rule")
    model_m = _score(raw_packages, "model")
    reader = "model" if model_m["decision_agreement_pct"] > rule_m["decision_agreement_pct"] + 1 else "rule"
    packages = [apply_reader(p, reader) for p in raw_packages]
    n_plan = sum(p["n_plan"] for p in packages)
    n_hold = sum(p["n_hold"] for p in packages)
    metrics = {
        "n_packages": n_packages,
        "n_welds": rule_m["n"],
        "reader": reader,
        "rule": rule_m,
        "model": model_m,
        "n_plan": n_plan,
        "n_hold": n_hold,
        "showcase_id": packages[0]["id"],
        "note": "Drawn images and an illustrative WPS table. Not shop photographs and not a welding procedure.",
    }
    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    (results / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    (results / "packages.json").write_text(json.dumps({"packages": packages, "metrics": metrics}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
