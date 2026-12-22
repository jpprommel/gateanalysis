#!/usr/bin/env bash
# From cut clips to the graded summary. Safe to re-run: finished stages are skipped. Delete a stage's folder to redo it.
#   GAIT_SESSION=~/gait/2026-01-10 ./run_session.sh
# Needs: clips/ (cut.py), intr_final.json. Optional: intr_alt.json (second plausible lens calibration, strongly recommended),
#        OPENCAP_PIPELINE=<opencap-core>/opensimPipeline for the second body model.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
export GAIT_SESSION="$(cd "${GAIT_SESSION:-.}" && pwd)"
export PYTHONPATH="$HERE"
cd "$GAIT_SESSION"
cfg() { python "$HERE/session.py" "$@"; }
WALKS=$(cfg walks); H=$(cfg height); M=$(cfg mass); SIDE=$(cfg side)
[ -f intr_final.json ] || { echo "Missing intr_final.json. Run intrinsics.py, check the result (docs/04), then copy intrinsics.json to intr_final.json."; exit 1; }
mkdir -p pose out alt ik reports

for w in $WALKS; do for c in side rear; do
  [ -f "pose/${w}_$c.npz" ] || python "$HERE/pose_runner.py" "clips/${w}_$c.mp4" "pose/${w}_$c" 8
done; done

geometry() {  # $1 intrinsics  $2 extrinsics to write: one geometry shared by all walks
  [ -f "$2" ] && return
  python "$HERE/recon3d.py" pooled_side.npz pooled_rear.npz "$1" "pooled_${2%.json}" "$H"
  python "$HERE/pool_keypoints.py" freeze "pooled_${2%.json}_calib.json" "$2"
}
[ -f pooled_side.npz ] || python "$HERE/pool_keypoints.py" pool
geometry intr_final.json extr_primary.json
[ -f intr_alt.json ] && geometry intr_alt.json extr_alt.json

for w in $WALKS; do
  COND=$(cfg condition "$w")
  [ -f "out/$w.trc" ] || python "$HERE/recon3d.py" "pose/${w}_side.npz" "pose/${w}_rear.npz" intr_final.json "out/$w" "$H" extr_primary.json | tee "out/$w.log"
  if [ ! -f "ik/$w/kinematics/$w.mot" ]; then
    mkdir -p "ik/$w/pose-3d"; cp "out/$w.trc" "ik/$w/pose-3d/"
    sed "s/__HEIGHT_M__/$H/; s/__MASS_KG__/$M/" "$HERE/Pose2Sim_Config.toml" > "ik/$w/Config.toml"
    (cd "ik/$w" && python -c "from Pose2Sim import Pose2Sim; Pose2Sim.kinematics()" > ik.log 2>&1) || { echo "Inverse kinematics failed for $w, see ik/$w/ik.log"; exit 1; }
  fi
  [ -f "reports/$w/results.json" ] || gaitkit analyze --trc "out/$w.trc" --mot "ik/$w/kinematics/$w.mot" \
    --side-video "clips/${w}_side.mp4" --side-json "out/${w}_json_side" --rear-video "clips/${w}_rear.mp4" --rear-json "out/${w}_json_rear" \
    --side-offset 0 --rear-offset 0 --json-numbering synced --op "$SIDE" --footwear "$COND" --out "reports/$w"
  # cross-check 1: planar angles, no OpenSim
  [ -f "reports/${w}__planar/results.json" ] || gaitkit analyze --trc "out/$w.trc" --no-video --op "$SIDE" --footwear "$COND" --out "reports/${w}__planar"
  # cross-check 2: the alternative lens calibration
  if [ -f extr_alt.json ] && [ ! -f "reports/${w}__altcal/results.json" ]; then
    python "$HERE/recon3d.py" "pose/${w}_side.npz" "pose/${w}_rear.npz" intr_alt.json "alt/$w" "$H" extr_alt.json > "alt/$w.log"
    gaitkit analyze --trc "alt/$w.trc" --no-video --op "$SIDE" --footwear "$COND" --out "reports/${w}__altcal"
  fi
  # cross-check 3: OpenCap's body model on the same 3D points
  if [ -n "${OPENCAP_PIPELINE:-}" ] && [ ! -f "reports_opencap/$w/results.json" ]; then
    python "$HERE/opencap/oc_chain.py" "$w" "out/$w.trc" "opencap/$w" "$H" "$M"
    gaitkit analyze --trc "out/$w.trc" --mot "opencap/$w/$w.mot" --no-video --op "$SIDE" --footwear "$COND" --out "reports_opencap/$w"
  fi
done
python "$HERE/summarize.py"
if [ -n "${OPENCAP_PIPELINE:-}" ]; then python "$HERE/opencap/compare.py"; python "$HERE/opencap/make_viewer.py"; fi
python "$HERE/make_summary.py"
