# Playbook: walking session

Input: a side and a rear recording of the same treadmill walks. Output: `reports/index.html`, one report per walk with overlay videos, and `summary.json`. Background and settings: [`docs/04-walking-pipeline.md`](../docs/04-walking-pipeline.md).

Start with [`00-intake.md`](00-intake.md).

## Steps

**1. Session folder.** Create a folder outside the repository. Copy `config/session.example.toml` to it as `session.toml` and fill it in. `export GAIT_SESSION=<folder>`.

**2. Sync.** `python walking/sync_audio.py side.MOV rear.MOV` for each pair. Put the number in `rear_minus_side_s`.
- Gate: both halves agree within 20 ms. If not, stop. One recording probably paused.
- Gate: after cutting, pick one visible event such as a heel strike and check it lands on the same frame in both clips.

**3. Cut.** Choose windows of steady walking from the contact sheet, leaving out the first and last few steps. `python walking/cut.py`.

**4. Lens calibration.** `python walking/intrinsics.py`. Read the output with suspicion.
- Good: 20 or more varied board views, error under 0.5 px. Copy `intrinsics.json` to `intr_final.json`.
- Few or similar views: the focal length is a guess. Try a grid of focal lengths, reconstruct with each, and keep the pair with the lowest reprojection error and the best left–right match of thigh, shin and foot length. Save the best as `intr_final.json`.
- **Always** save a second plausible calibration as `intr_alt.json`. Without it no result can be better than Provisional.

**5. Run.** `walking/run_session.sh`. Add `OPENCAP_PIPELINE=<opencap-core>/opensimPipeline` for the second body model. It skips finished stages, so re-running is safe.

**6. Check the reconstruction before reading any angle.** From `out/<walk>.log`:

| Check | Expect | If not |
|---|---|---|
| Angle between cameras | Close to what you saw in the footage | Calibration or sync is wrong |
| Median joint error | About 5 px or less at 1080×1920 | Sync, then focal length |
| Left and right thigh, shin, foot | Within about 1 cm of each other | Focal length |
| Side-view swaps fixed | A few percent at most | Over 20%: look at the 2D tracking |
| Scale check in `index.html` | 0.97–1.03 | Wrong height, speed or frame rate |

**7. Watch the overlays.** At least three moments per walk, both cameras. Check the dots are on the person and not on the mirror image, and that red segments match what you see.

**8. Read the grades** in `reports/index.html`. Write up with [`04-reporting.md`](04-reporting.md). Finish with [`05-qa-checklist.md`](05-qa-checklist.md).

## Known traps

- **Mirror in front of the treadmill.** The tracker follows the largest person near the last position. Make sure the first frame of each clip has the real person as the largest figure.
- **Per-walk reports disagree with each other.** They are supposed to. One walk is not a finding. Use the summary.
- **Big-toe bend from this pipeline is not usable.** The body model barely moves that joint and the 26-point set has no point at the toe joint. The code refuses to grade it as solid.
- **Push-off timing at 30 fps is coarse.** One frame is about 3% of a stride.
- **The textbook reference curves are approximate.** Do not say "abnormal" because of them alone.
