# Walking pipeline

From two phone recordings to graded right-versus-left differences.

```mermaid
flowchart TD
  R[side.MOV + rear.MOV] -->|sync_audio.py| O[time offset]
  O -->|cut.py| C[synced clips, 30 fps]
  C -->|intrinsics.py| L[focal lengths]
  C -->|pose_runner.py| P[26 body points per frame]
  P -->|pool_keypoints.py + recon3d.py| G[one shared camera geometry]
  L --> G
  G -->|recon3d.py per walk| T[3D skeleton .trc]
  T -->|Pose2Sim + OpenSim| M[joint angles .mot]
  M -->|gaitkit| W[report and overlay videos per walk]
  T -->|gaitkit, no OpenSim| X1[check 1: planar angles]
  P -->|second calibration| X2[check 2]
  T -->|oc_chain.py| X3[check 3: OpenCap body model]
  W & X1 & X2 & X3 -->|summarize.py, compare.py, make_summary.py| S[graded summary]
```

## Install

Python 3.11–3.13 and ffmpeg.

```bash
python3 -m venv ~/gaitenv && source ~/gaitenv/bin/activate
pip install -e gaitkit rtmlib onnxruntime
python -c "import opensim, Pose2Sim"      # if opensim fails: conda install -c opensim-org opensim
```

Pose models: download and unzip into `~/.cache/rtmlib/hub/checkpoints/`, or point `RTMLIB_CKPT` at another folder.

- [YOLOX-m person detector](https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/yolox_m_8xb8-300e_humanart-c2c7a14a.zip)
- [RTMPose-m, 26 points](https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/rtmpose-m_simcc-body7_pt-body7-halpe26_700e-256x192-4d3e73dd_20230605.zip)

`pose_runner.py` expects the two `.onnx` files directly in that folder, named like the zips. If unzipping leaves an `end2end.onnx`, rename it.

Second body model, optional but recommended: clone [opencap-core](https://github.com/opencap-org/opencap-core) and set `OPENCAP_PIPELINE=<clone>/opensimPipeline`.

## Run

```bash
mkdir -p ~/gait/my-session && cp config/session.example.toml ~/gait/my-session/session.toml   # edit it
export GAIT_SESSION=~/gait/my-session
python walking/sync_audio.py $GAIT_SESSION/shoes_side.MOV $GAIT_SESSION/shoes_rear.MOV         # -> rear_minus_side_s
python walking/cut.py
python walking/intrinsics.py && cp $GAIT_SESSION/intrinsics.json $GAIT_SESSION/intr_final.json  # check it first
walking/run_session.sh
open $GAIT_SESSION/reports/index.html
```

Pose estimation ran at 8–10 frames per second on a two-core CPU: about 4 minutes per one-minute clip and camera. The rest is a few minutes per walk.

## What each step does

**Sync.** Onset envelopes at 400 Hz are cross-correlated over the full recording, then refined on whitened 8 kHz audio near that lag. One pass on raw audio gives several near-equal peaks. The script checks each half separately.

**Lens calibration.** One focal length per camera, principal point fixed at the centre, no distortion. With varied board views this is well determined. With few, it is not. In the first real session the boards gave 3144 and 1452 px, but 2700 and 1600 px gave lower reprojection error and better-matched leg lengths. Both were kept, and only findings that survived both were reported.

**2D pose.** YOLOX finds the person every 8 frames; RTMPose tracks 26 points between. With several people in view it follows the box that overlaps the last one, which is how it ignores a mirror.

**Camera geometry from the body.** Cameras 90° apart rarely see one board together, so the walker is the calibration object. Joints seen in both views give the essential matrix (RANSAC), refined by bundle adjustment. All walks are pooled, because neither camera moved. The first session gave 87° with about 5 px median error.

**3D.** Each frame is solved twice, with the side view's left and right as labelled and swapped, and the better one is kept. Points with more than 25 px error or confidence under 0.35 are dropped. Up is the normal of the plane through the lowest foot points, forward is heel to toe, and scale sets thigh + shin to 0.491 × height. Smoothing is Savitzky–Golay, 7 frames, order 2.

**Joint angles.** Pose2Sim scales an OpenSim model and runs inverse kinematics. Segment *scaling* is symmetric; motion is free to differ between sides. Marker error in the first session was about 3 cm RMS, largest at the head.

**Gait metrics.** Walking direction is the backward motion of the heels on the belt. Heel strike and toe-off use the Zeni method: heel and toe position relative to the pelvis. Strides of 0.6–2.2 s are kept and stretched to 101 points.

| Metric | Definition |
|---|---|
| `fpa` | Heel-to-big-toe direction against walking direction, 15–45% of stride. Toe-out positive |
| `ankle_df` | Peak dorsiflexion in mid-stance |
| `ankle_pf` | Peak plantarflexion at push-off. More negative is more |
| `hip_ext` | Peak hip extension. More negative is more |
| `knee_load`, `knee_swing` | Knee bend just after landing; peak in swing |
| `step_width` | Side-to-side distance between heels at heel strike |
| `stance` | Share of the stride on that foot |

**Grading.** See [Interpreting results](08-interpreting-results.md).

## Session folder

```
session.toml                 settings (personal, never commit)
clips/  pose/                synced clips, 2D points
intr_final.json intr_alt.json   two lens calibrations
extr_primary.json extr_alt.json shared camera geometry for each
out/  alt/                   3D skeletons with each calibration
ik/                          OpenSim angles
reports/<walk>/              per-walk report, plus __planar and __altcal checks
reports_opencap/ opencap/    second body model, 3D viewer
summary.json reports/index.html   the result
```

## `gaitkit run` or `run_session.sh`?

`gaitkit init` + `gaitkit run` drives Pose2Sim from calibration to report and needs one still checkerboard seen by both cameras. It has only been tested on synthetic data. `run_session.sh` needs no shared board and is what the real session used. Prefer it.

## Workarounds in the code

- Pose2Sim 0.10.49: intrinsics from video never extracted frames, and extrinsics crashed with the confirmation window off. `gaitkit/pose2sim_project.py` works around both.
- Pose2Sim's marker augmentation wrote a broken header for these files, so `oc_chain.py` runs the networks itself.
- OpenSim joins the setup folder onto absolute paths, so `oc_chain.py` changes directory and passes file names.
- `finalizeConnections()` crashed on the OpenCap model and is left out.

## Versions

First real session: Python 3.13.18, pose2sim 0.10.49, opensim 4.6, rtmlib 0.0.16, onnxruntime 1.31.1. Re-checked for this repository with pose2sim 0.10.51: reconstruction identical to the original, joint angles within 0.4° (median) on a 10-second excerpt.
