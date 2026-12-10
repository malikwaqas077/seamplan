# SeamPlan

**Live demo:** https://waqas-thinkcentre-m91p.tail92ae0.ts.net/seamplan/ · **Video walkthrough:** attached to the [v0.1.0 release](https://github.com/malikwaqas077/seamplan/releases/tag/v0.1.0)

**From an IFC weld schedule and a fit-up picture to a fabrication card a planner can check.**

[![CI](https://github.com/malikwaqas077/seamplan/actions/workflows/ci.yml/badge.svg)](https://github.com/malikwaqas077/seamplan/actions/workflows/ci.yml)

A demonstrator built by Waqas Ahmad for the University of Sheffield × Power System Services Knowledge Transfer Partnership (AI Innovation Lead, ref 3401). The project is an intelligent weld fabrication platform on BIM/IFC models, for the steelwork Power System Services fabricates in Chesterfield. SeamPlan is a small, end-to-end version of one loop in that job: read the model, look at the joint, and say whether it can be planned or should be held.

```
IFC weld schedule ─► members, weld type, length, design gap
                              │
drawn fit-up image ─► pixel rule (and a regression, scored beside it)
                              │
        illustrative WPS window ─► PLAN or HOLD, with the reason
                              │
                     fabrication card ─► sequence and minutes
```

> The packages, photographs, weld sizes and procedure limits are invented. The photographs are drawn, not taken in a bay. The procedure limits are not a Power System Services welding procedure and they are not EN ISO 5817. A hold is a question for a person. This does not accept a weld.

![Fabrication card](docs/card.png)

## Results on 24 synthetic packages (119 welds)

Scored against the parameters the pictures were drawn with (`python scripts/build.py`). Training images are a separate set of 300, so these figures are the held-out packages.

| Reader | Preparation | Gap error | Same plan/hold as a correct reading |
|---|---|---|---|
| Pixel rule (used on the card) | 100% | 0.06 mm | 97.5% |
| Linear regression on the same measurements | 100% | 0.07 mm | 95.8% |

The card uses the pixel rule. On these drawn images it matched the known decision a little more often than the regression. 66 welds planned, 53 held. The misses are gaps that sit close to a procedure limit, where a fraction of a millimetre changes the call.

## What it does

1. **Reads a small IFC4 file.** Project, beams, plates, and one `WeldSchedule` property set per weld (type, length, leg, design gap, members, execution class, procedure id). This is not an issued fabrication model. The reader only understands this subset.
2. **Looks at a fit-up image.** The picture is drawn: two plates, a dark gap, and a shape for fillet, square butt or single-V. A pixel rule estimates the preparation and the root gap. A logistic regression and a linear regression are trained on a separate drawn set and scored beside the rule.
3. **Checks an illustrative window.** Fillet gap 0 to 2 mm, square butt 1 to 3 mm, single-V 1.5 to 4 mm. If the picture's preparation does not match the IFC weld, or the gap is outside the window, the weld is a hold and the reason is one sentence.
4. **Writes the card.** Ready welds go longest first. Each planned weld gets a setup allowance plus length divided by an illustrative travel speed. Holds stay off the sequence.

## Run it

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python scripts/build.py
streamlit run app.py
pytest
```

## What it does not do

- It does not read a coordinated IFC from a detailer. Next step on a real project would be their export, with IfcOpenShell, including the weld data they actually store.
- It does not look at a photograph from a workshop. Lighting, scale, spatter and access are not in these pictures.
- It does not replace a welding coordinator, and it does not claim compliance with a code.
- It is a prototype. The live platform at Self Service Technology is a different industry. This one is not high TRL.

Built for Sheffield × Power System Services. Waqas Ahmad · [github.com/malikwaqas077/seamplan](https://github.com/malikwaqas077/seamplan)
