"""IFC round-trip, fit-up rule, and the plan/hold decision."""
from pathlib import Path

import numpy as np

from seamplan.decide import decide_weld, load_wps
from seamplan.ifc import read_ifc, write_ifc
from seamplan.synth import package_spec, write_package
from seamplan.vision import render, rule_read


def test_ifc_roundtrip(tmp_path: Path):
    spec = package_spec(0, np.random.default_rng(1))
    public = {
        "id": spec["id"],
        "title": spec["title"],
        "members": spec["members"],
        "welds": [{k: v for k, v in w.items() if not k.startswith("photo")} for w in spec["welds"]],
    }
    path = tmp_path / "pkg.ifc"
    write_ifc(public, path)
    parsed = read_ifc(path)
    assert parsed["id"] == "PSS-SYN-001"
    assert len(parsed["welds"]) == 4
    by_id = {w["weld_id"]: w for w in parsed["welds"]}
    assert by_id["W-02"]["weld_type"] == "fillet"
    assert by_id["W-02"]["length_mm"] == 640
    assert by_id["W-04"]["weld_type"] == "single_v"
    assert {m["kind"] for m in parsed["members"]} == {"beam", "plate"}


def test_rule_reads_drawn_fitup():
    rng = np.random.default_rng(7)
    for joint, gap in (("fillet", 1.2), ("square_butt", 2.0), ("single_v", 2.4), ("fillet", 3.4)):
        for _ in range(5):
            reading = rule_read(render(joint, gap, rng))
            assert reading["joint_type"] == joint
            assert abs(reading["gap_mm"] - gap) < 0.45


def test_holds_when_photo_disagrees_with_ifc(tmp_path: Path):
    rng = np.random.default_rng(3)
    spec = package_spec(0, rng)
    written = write_package(spec, tmp_path, tmp_path, rng)
    from PIL import Image

    from seamplan.vision import rule_read as read_rule

    wps = load_wps()
    by_id = {w["weld_id"]: w for w in spec["welds"]}
    decisions = {}
    for weld in spec["welds"]:
        image = np.array(Image.open(tmp_path / f"{spec['id']}_{weld['weld_id']}.png").convert("RGB"))
        reading = read_rule(image)
        public = {k: v for k, v in weld.items() if not k.startswith("photo")}
        decisions[weld["weld_id"]] = decide_weld(public, reading["joint_type"], reading["gap_mm"], wps)["decision"]
        assert reading["joint_type"] == by_id[weld["weld_id"]]["photo_type"]
    assert decisions["W-01"] == "PLAN"
    assert decisions["W-02"] == "HOLD"
    assert decisions["W-03"] == "HOLD"
    assert decisions["W-04"] == "PLAN"
    assert written["truth"]["W-02"]["joint_type"] == "square_butt"
