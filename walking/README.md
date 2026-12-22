# walking

Two-camera walking session, from recordings to graded summary. Guide: [`docs/04-walking-pipeline.md`](../docs/04-walking-pipeline.md). Every script reads `session.toml` from the folder in `GAIT_SESSION`.

| Script | In → out |
|---|---|
| `sync_audio.py` | two recordings → time offset |
| `cut.py` | recordings → matched 30 fps clips |
| `intrinsics.py` | checkerboard clips → focal lengths |
| `pose_runner.py` | clip → 26 body points per frame |
| `pool_keypoints.py` | all walks → one shared camera geometry |
| `recon3d.py` | two sets of 2D points → 3D skeleton |
| `summarize.py` | per-walk reports → which differences hold up |
| `make_summary.py` | → `reports/index.html` |
| `opencap/` | second body model, comparison, 3D viewer |
| `run_session.sh` | everything after calibration, in order |
