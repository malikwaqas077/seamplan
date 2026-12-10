"""SeamPlan dashboard. Synthetic IFC packages only."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results" / "packages.json"

st.set_page_config(page_title="SeamPlan", page_icon="🔩", layout="wide")
st.title("SeamPlan")
st.caption(
    "Synthetic demonstrator for the University of Sheffield × Power System Services KTP "
    "(AI Innovation Lead, ref 3401). Drawn fit-up images, invented weld sizes, illustrative "
    "procedure limits. Not their model and not a welding procedure."
)

if not RES.exists():
    st.error("No results yet. From the repo root run: python scripts/build.py")
    st.stop()

blob = json.loads(RES.read_text(encoding="utf-8"))
packages = blob["packages"]
metrics = blob["metrics"]
labels = {p["id"]: f"{p['id']}  ·  {p['title']}" for p in packages}
choice = st.sidebar.selectbox("Package", list(labels), format_func=lambda k: labels[k], index=0)
package = next(p for p in packages if p["id"] == choice)
reader = metrics["reader"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Welds", len(package["welds"]))
c2.metric("Plan", package["n_plan"])
c3.metric("Hold", package["n_hold"])
c4.metric("Ready minutes", package["minutes_ready"])
st.caption(f"Decisions on this page use the {reader}. Both readers are scored under Accuracy.")

tabs = st.tabs(["1 · Model", "2 · Fit-up", "3 · Fabrication card", "4 · Accuracy", "5 · Limits"])

with tabs[0]:
    st.subheader("IFC weld schedule")
    st.write(
        "Read from a minimal IFC4 file: members, weld type, length, design gap and the "
        "illustrative procedure id. A detailer would issue a much larger model. This reader "
        "only understands the property set SeamPlan writes."
    )
    frame = pd.DataFrame(package["welds"])[
        ["weld_id", "member_a", "member_b", "weld_type", "length_mm", "leg_mm", "design_gap_mm", "execution_class", "wps_id"]
    ]
    st.dataframe(frame, hide_index=True, use_container_width=True)

with tabs[1]:
    st.subheader("Fit-up check")
    weld_ids = [w["weld_id"] for w in package["welds"]]
    picked = st.selectbox("Weld", weld_ids, index=1 if len(weld_ids) > 1 else 0)
    weld = next(w for w in package["welds"] if w["weld_id"] == picked)
    left, right = st.columns([1, 1])
    with left:
        st.image(str(ROOT / weld["image"]), caption="Drawn fit-up, not a shop photograph")
    with right:
        st.markdown(f"**{weld['decision']}**")
        st.write(weld["reason"])
        st.write(
            f"IFC weld: {weld['weld_type']}, design gap {weld['design_gap_mm']:.1f} mm, "
            f"{weld['length_mm']:.0f} mm long."
        )
        st.write(
            f"Reading ({reader}): {weld['shown_type']}, gap {weld['shown_gap_mm']:.1f} mm."
        )
        st.write(
            f"Scoring label (how the picture was drawn, not a sensor): "
            f"{weld['truth_type']}, {weld['truth_gap_mm']:.1f} mm."
        )

with tabs[2]:
    st.subheader("Fabrication card")
    st.write("Ready welds, longest first. Holds stay off the sequence until someone clears them.")
    card = pd.DataFrame(package["welds"])[
        ["sequence", "weld_id", "member_a", "member_b", "shown_type", "shown_gap_mm", "decision", "minutes", "reason"]
    ]
    st.dataframe(card, hide_index=True, use_container_width=True)
    st.write(f"Ready time on this package: {package['minutes_ready']} minutes, including a setup allowance on each planned weld.")

with tabs[3]:
    st.subheader("Held-out packages")
    st.write(
        f"{metrics['n_welds']} welds in {metrics['n_packages']} synthetic packages, "
        "scored against the drawing parameters. The training images are a separate set."
    )
    rows = []
    for name in ("rule", "model"):
        row = metrics[name]
        rows.append({
            "reader": name,
            "prep accuracy %": row["type_accuracy_pct"],
            "gap error mm": row["gap_mae_mm"],
            "same decision as a correct reading %": row["decision_agreement_pct"],
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    st.write(f"The card uses the {reader}, because that is the one that matched the known decision more often on this set (a tie goes to the rule).")
    st.write(f"Across the set: {metrics['n_plan']} plan, {metrics['n_hold']} hold.")

with tabs[4]:
    st.subheader("What this is not")
    st.markdown(
        """
- The photographs are drawn. A bay has lighting, scale, spatter and access that these pictures do not.
- The IFC files are a small subset (project, beam, plate, a weld property set). They are not an issued model.
- The procedure windows are illustrative. They are not Power System Services' WPS library and they are not EN ISO 5817.
- A hold is a question for a planner or a welding coordinator. The demo does not accept a weld.
- Nothing here is high TRL. Using it on their work would mean their IFC export, their procedures, and photographs from the shop, then a check with the people who plan the work.
        """
    )
