# Calf raise and big-toe pipeline

2D measurement from the outline of the lower leg. No camera calibration is involved.

| Script | Does |
|---|---|
| `segments.py`, `analyze_cfg.py` | Session settings: set times, cameras, standing leg, foot length. **Edit first.** The values there are a worked example |
| `masks.py` | U²-Net outline, 10 per second, on a crop around the lower legs. Resumable |
| `geom.py`, `series.py`, `run_series.py` | Outline to ankle point, shin line, heel, foot pivot, per frame |
| `analyze.py` | Reps and per-rep metrics → `results.json` |
| `render.py` | Overlay video of both cameras with a live heel-height trace |
| `cut_clips.py` | One synced clip per set and camera from the originals |
| `toe_init.py`, `toe_track.py`, `toe_analyze.py`, `toe_render.py` | Skin marks → big-toe bend and arch height |
| `report.py` | `index.html` with numbers and right–left comparison |

## Run

Needs numpy, scipy, opencv, onnxruntime, matplotlib, ffmpeg and [`u2net_human_seg.onnx`](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net_human_seg.onnx). Input is one full-length synced video per camera and session, named like `A_iphone.mp4` and `A_ipad.mp4`, 1080×1920 at 30 fps.

```bash
cd calf_raise
python masks.py      SYNCED MASKS u2net_human_seg.onnx 1500   # repeat until it prints ALLDONE
python run_series.py MASKS SYNCED SERIES
python analyze.py    SERIES RESULTS
python render.py     SERIES RESULTS SYNCED REPORT/videos
# only if marks were drawn on the skin and toe_init.py is filled in
python toe_track.py   SYNCED RESULTS/results.json MARKS
python toe_analyze.py MARKS SERIES RESULTS
python toe_render.py  RESULTS SYNCED REPORT/videos
python report.py     RESULTS REPORT
```

**Keep the synced full-length videos and the masks.** Outlines are the slow step, and rendering needs the videos.

## How each number is made

- **Heel height.** Back-bottom corner of the heel above the floor line. Centimetres come from the foot length you enter, so an error there scales every height, equally on both sides.
- **Foot angle.** Heel corner to the pivot under the ball of the foot, against the floor. Needs no ruler.
- **Ankle point.** Narrowest part of the lower leg above the heel, seen from behind.
- **Heel tilt.** Angle between the shin line and the line from ankle point to heel centre. Positive = heel tips inward. Sensitive to the camera being square behind the heel.
- **Wobble.** Side-to-side movement of the ankle point after slow drift is removed.
- **Rep.** From the heel leaving the floor to its return. Reps under 75% or over 130% of the set's median height, or shorter than 0.7 s, are excluded and counted.
- **Background gate.** Pixels that match the empty scene are removed, because the network spills onto skirting boards and walls.
- **Skin marks.** Optical flow predicts where each mark goes; it then snaps to the centre of the dark spot so it cannot drift.
- **Big-toe bend.** Angle between the navicular-to-joint line and the joint-to-toe line, relative to standing flat.

## Comparing feet

`report.py` calls a difference **Consistent** only when every set of one foot lies beyond every set of the other, with at least two sets each. Otherwise **Overlaps**. This rule is stricter than the one used in the first write-up, so an old "solid" item may now read Overlaps.

**Always compare toe bend at equal heel height.** A calf that lifts less makes the toe look stiff when it is not.

## Reference values

A 2025 study of 500 healthy adults reported median peak heel heights of 9.3 and 9.6 cm for the two legs ([Sleeswijk Visser et al.](https://doi.org/10.1016/j.bjpt.2025.101188)). It used a different measuring method, so treat it as a rough backdrop. The big-toe joint should allow at least 35–40° of upward bend, with 70–90° typical ([QUT podiatry anatomy](https://podiatry-anatomy-app.qut.edu.au/content/joints/1st-mtp-joint-rom.html)).

## Not built yet

Real 3D of the foot (filming set-up B in the [capture guide](03-capture-foot-and-calf.md)), a fatigue measure across reps, and automated tests with synthetic outlines.
