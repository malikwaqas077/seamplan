"""Record a captioned walkthrough. The mp4 stays out of this repo.

    streamlit run app.py --server.port 8651 --server.headless true
    python scripts/record_demo.py /path/to/SeamPlan_Demo_Waqas_Ahmad.mp4
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = "http://localhost:8651"
OUT = Path(sys.argv[1]).resolve()
TMP = OUT.parent / "_video_tmp"
W, H = 1440, 900
M = json.loads((ROOT / "results" / "metrics.json").read_text(encoding="utf-8"))
RULE, MODEL = M["rule"], M["model"]

OVERLAY_JS = """
([kind, title, sub]) => {
  let el = document.getElementById('tl-cap');
  if (!el) { el = document.createElement('div'); el.id = 'tl-cap'; document.body.appendChild(el); }
  if (kind === 'none') { el.style.display = 'none'; return; }
  if (kind === 'card') {
    el.style.cssText = 'display:flex;position:fixed;inset:0;z-index:2147483647;background:linear-gradient(160deg,#1c2430,#3d4f63);' +
      'color:#fff;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:60px;' +
      'font-family:Segoe UI,Arial,sans-serif;';
    el.innerHTML = '<div style="font-size:52px;font-weight:700;margin-bottom:22px">' + title + '</div>' +
                   '<div style="font-size:26px;line-height:1.45;max-width:1100px">' + sub + '</div>';
  } else {
    el.style.cssText = 'display:block;position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:2147483647;width:1180px;' +
      'background:rgba(22,28,36,.94);color:#fff;padding:16px 26px;border-radius:12px;' +
      'font-family:Segoe UI,Arial,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.35);';
    el.innerHTML = '<div style="font-size:15px;letter-spacing:.06em;text-transform:uppercase;color:#c5d0dc;margin-bottom:6px">' +
                   title + '</div><div style="font-size:22px;line-height:1.4">' + sub + '</div>';
  }
}
"""


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True)
    frames: list[tuple[Path, float]] = []

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)
        except Exception:
            browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": W, "height": H})
        page.goto(URL)
        page.get_by_text("IFC weld schedule").wait_for(timeout=120_000)
        page.wait_for_timeout(600)

        def snap(kind, title="", sub="", hold=4.0):
            page.evaluate(OVERLAY_JS, [kind, title, sub])
            page.wait_for_timeout(250)
            path = TMP / f"frame_{len(frames):03d}.png"
            page.screenshot(path=str(path), full_page=False)
            frames.append((path, hold))

        def tab(name):
            page.get_by_role("tab", name=name).click()
            page.wait_for_timeout(900)

        snap(
            "card",
            "SeamPlan",
            "From an IFC weld schedule and a fit-up picture to a fabrication card"
            "<br><br><span style='font-size:22px'>A demo by <b>Waqas Ahmad</b> for the Sheffield × "
            "Power System Services KTP (ref 3401)<br><br>"
            "Synthetic packages · drawn pictures · illustrative procedure limits</span>",
            8.0,
        )
        snap(
            "bar",
            "A synthetic substation gantry",
            "Four welds from a small IFC file. Two can be planned. Two are held, because the picture does not match the model or the gap is outside the window.",
            18.0,
        )
        tab("2 · Fit-up")
        snap(
            "bar",
            "Fit-up · W-02 is a hold",
            "The IFC weld is a fillet. The drawn picture is a square butt, with a gap of about 1 mm. The card stops that weld and says so in one line. A planner would clear it, not the program.",
            20.0,
        )
        tab("3 · Fabrication card")
        snap(
            "bar",
            "Fabrication card",
            "Ready welds, longest first: W-04 then W-01, about 25 minutes including setup. W-02 is the preparation clash. W-03 is a fillet on both sides, but the drawn gap is 3.5 mm and the window stops at 2 mm, so it is held too.",
            20.0,
        )
        tab("4 · Accuracy")
        snap(
            "bar",
            "Measured on 119 held-out welds",
            f"The pixel rule is right on preparation, 0.06 mm out on gap, and the same plan or hold as a correct reading on {RULE['decision_agreement_pct']}% of welds. "
            f"The regression is close ({MODEL['decision_agreement_pct']}%) and does not beat it, so the card uses the rule.",
            18.0,
        )
        tab("5 · Limits")
        snap(
            "bar",
            "Limits",
            "Drawn pictures, a toy IFC subset, illustrative procedure windows. Not their model, not a welding procedure, not a weld acceptance. The KTP work is their IFC export, their procedures, and photographs from the shop.",
            16.0,
        )
        snap(
            "card",
            "github.com/malikwaqas077/seamplan",
            "Python · IFC · computer vision · scikit-learn · Streamlit · pytest · v0.1.0"
            "<br><br><span style='font-size:22px'>Built for Sheffield × Power System Services"
            "<br><br>Waqas Ahmad · malikwaqas077@gmail.com</span>",
            8.0,
        )
        browser.close()

    list_path = TMP / "frames.txt"
    lines = []
    for path, dur in frames:
        lines.append(f"file '{path}'")
        lines.append(f"duration {dur:.2f}")
    lines.append(f"file '{frames[-1][0]}'")
    list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [
            ffmpeg, "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(list_path),
            "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
            "-crf", "28", "-preset", "medium", "-movflags", "+faststart",
            str(OUT),
        ],
        check=True,
    )
    shutil.rmtree(TMP, ignore_errors=True)
    print("wrote", OUT, OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
