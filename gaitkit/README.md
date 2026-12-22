# gaitkit

Two-phone treadmill gait analysis built on Pose2Sim (Univ. Grenoble Alpes). You give it two walking videos and the
checkerboard clips. It gives you one `report.html` per session containing:

- overlay videos of your walking with the tracked joints drawn on, where the operated leg turns red when it moves differently
  from your other leg;
- a side panel drawing your operated leg over two "ghosts": an approximate textbook reference and your other leg mirrored;
- ranked focus areas, each with the measured evidence, the muscles involved, exercises and walking cues;
- joint-angle curves, a numbers table with a confidence label per measure, and the run log.

Everything stays on your computer. The findings are hypotheses from video, not diagnoses. Check exercises with your surgeon or PT.

## Quick start (your laptop)

Pose estimation must run on your laptop: it downloads the RTMPose model on the first run, so you need internet then.

```bash
# 1. Python 3.11 environment (3.10-3.12 work)
python3.11 -m venv ~/gaitenv && source ~/gaitenv/bin/activate      # Windows: py -3.11 -m venv gaitenv; gaitenv\Scripts\activate
pip install -e /path/to/gaitkit           # installs pose2sim, opencv, imageio-ffmpeg and the `gaitkit` command
python -c "import opensim" || echo "OpenSim missing: see below"
```

OpenSim (for the 3D joint angles): `pip install pose2sim` usually brings it. If `import opensim` fails, use conda instead:
`conda create -n gait python=3.11 -y && conda activate gait && conda install -c opensim-org opensim -y && pip install -e /path/to/gaitkit`.
Without OpenSim gaitkit still works, using planar angles (shown as lower quality in the report).

```bash
# 2. Make a session folder (letter or tabloid checkerboard; your height makes scaling more stable)
gaitkit init ~/gait/2026-11-15 --board tabloid --op R --height 1.78 --speed "2.5 mph" --footwear "shoes"

# 3. Copy the clips where README_STEPS.txt in that folder says:
#    calibration/intrinsics/cam01/  checkerboard clip, camera A (side)    (once per phone)
#    calibration/intrinsics/cam02/  checkerboard clip, camera B (rear)
#    calibration/extrinsics/cam01/  clip with the board held STILL, seen by both phones (every session)
#    calibration/extrinsics/cam02/  same moment from camera B
#    videos/cam01_side.mp4, videos/cam02_rear.mp4   the walking clips (clap at the start)

# 4. Run everything
gaitkit run ~/gait/2026-11-15
# -> ~/gait/2026-11-15/report/report.html   (open in any browser)
```

Rough CPU runtime for two 30 s clips at 1080p/60 fps: pose estimation 5-20 min (depends on the laptop; much faster with a GPU),
calibration and triangulation 1-2 min, OpenSim 1-3 min, gaitkit analysis and videos about 1 min. These are estimates.

`gaitkit run` skips steps whose outputs already exist; `--force` redoes them. When a step fails, the message names the step and
what to check.

## Re-running only the analysis

No model weights needed, works anywhere with the Pose2Sim outputs:

```bash
gaitkit analyze ~/gait/2026-11-15                       # auto-finds pose-3d/*.trc, kinematics/*.mot, videos, JSON
gaitkit analyze ~/gait/2026-11-15 --flag-ref textbook   # red flags vs the textbook reference instead of your other leg
gaitkit analyze ~/gait/2026-11-15 --embed               # also inline a 10 s clip so report.html is a single file to share
gaitkit analyze --trc trial.trc --mot trial.mot --side-video cam01.mp4 --side-json pose-associated/cam01_json
```

Use `--reference my_ref.csv` to replace the approximate textbook curves with real speed-matched data (format in
`gaitkit/reference.py`; Fukuchi et al. 2018 treadmill data is the recommended source).

## Test without footage

```bash
python tools/make_synthetic.py /tmp/syn --faults R --people 3 --empty-every 50   # fake Pose2Sim session with known faults
gaitkit analyze /tmp/syn
```

Automated tests (about 1 minute, needs `pip install pytest` and ffmpeg/ffprobe on PATH):

```bash
cd tests && python -m pytest -q
```

They cover planted-fault detection and ranking, the left-operated mirror case, a clean walk with no flags, mm and
Z-up input, tracking gaps, slow walking, a too-short clip, .mot vs planar agreement, sync-offset frame alignment,
bystanders and empty frames in the pose JSON, H.264 output, report.html content (offline, no personal details beyond the
operated side), `--embed`, red flags in the video at the right point of the stride, and `gaitkit init` configs that
Pose2Sim's own reader accepts.

## Notes on Pose2Sim 0.10.49

gaitkit works around two calibration bugs in this version: intrinsics from a video do not extract frames (gaitkit
extracts the board frames itself), and extrinsics with the confirmation window off crash (gaitkit patches `findCorners`
at runtime). Extrinsics use one still per camera; gaitkit picks the moment both phones see the board.

## Limits

- The reference curves are approximate textbook shapes unless you pass `--reference`. Right-versus-left is more reliable.
- Video cannot measure strength, tightness, atrophy or overactivity, and cannot see deep foot muscles at all.
- Ankle, foot angle and big-toe values from phone video are the least precise. Trust right-vs-left and change over time.
- Treadmill only; keep the same speed and footwear between sessions.
- `gaitkit analyze` has been used on one real two-camera session. `gaitkit run`, which drives Pose2Sim's own calibration and pose
  steps, has only been tested on synthetic data: the real session used the scripts in `../walking/` instead.

## Layout

```
gaitkit/cli.py               init / run / analyze
gaitkit/pose2sim_project.py  Config.toml template, Pose2Sim step runner, output discovery, sync offsets, calibration helpers
gaitkit/analysis.py          TRC/MOT reading, unit and axis checks, events, strides, metrics, data quality
gaitkit/reference.py         textbook reference curves, CSV loader
gaitkit/recommend.py         findings -> muscles, exercises, walking cues
gaitkit/render.py            overlay videos and ghost panel (H.264)
gaitkit/report.py            report.html, results.json, curves.npz
tools/make_synthetic.py      synthetic Pose2Sim session for testing
tests/                       pytest suite
```
