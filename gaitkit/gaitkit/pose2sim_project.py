"""Pose2Sim project scaffolding, step runner and output discovery.

Keys and folder layout were checked against the installed Pose2Sim 0.10.49 source:
  - calibration/intrinsics/<cam>/ : a video or images of the moving checkerboard (frames extracted every N s)
  - calibration/extrinsics/<cam>/ : ONE image per camera with the board still and visible to both cameras.
    Pose2Sim reads only the first frame of a video, so gaitkit extracts the best synchronized still for you.
  - videos/                       : one walking video per camera, names sorting in the same order as the cams
  - corners are INNER corners given as [H, W]; square size in mm
  - outputs: pose/<video>_json, pose-sync/, pose-associated/, pose-3d/*.trc, kinematics/*.mot
"""
from __future__ import annotations

import hashlib
import logging
import re
import shutil
from pathlib import Path

import cv2
import numpy as np

BOARDS = {
    'letter': dict(corners=[4, 6], square=35, desc='US Letter, 7x5 squares of 35 mm (6x4 inner corners)'),
    'tabloid': dict(corners=[5, 9], square=40, desc='Tabloid 11x17, 10x6 squares of 40 mm (9x5 inner corners)'),
}
CAMS = ('cam01', 'cam02')
VIDEO_EXT = ('.mp4', '.mov', '.MP4', '.MOV', '.m4v', '.avi', '.mkv')

CONFIG_TEMPLATE = """# Pose2Sim configuration written by gaitkit for: 2 phones, treadmill walking, Body_with_feet (HALPE_26).
# Keys not listed here fall back to Pose2Sim defaults. Board: {board_desc}
# Corner counts are INNER corners as [H, W]; square sizes in mm.

[project]
multi_person = false
participant_height = {height}          # metres, or 'auto'. A measured value is more stable.
participant_mass = 70.0
frame_rate = 'auto'
frame_range = 'auto'                   # gaitkit maps frames through the TRC Frame# column

[pose]
pose_model = 'Body_with_feet'          # HALPE_26: heels, big toes and small toes
mode = 'balanced'                      # 'performance' if you have a GPU, 'lightweight' if slow
det_frequency = 4
device = 'auto'
backend = 'auto'
display_detection = false              # no pop-up windows, allows parallel processing
overwrite_pose = false
save_video = 'to_video'
output_format = 'openpose'

[synchronization]
synchronization_gui = false
display_sync_plots = false
save_sync_plots = true
keypoints_to_consider = ['RWrist', 'LWrist']   # the clap at the start of each clip
approx_time_maxspeed = 'auto'
time_range_around_maxspeed = 2.0
likelihood_threshold_synchronization = 0.4
filter_cutoff = 6
filter_order = 4

[calibration]
calibration_type = 'calculate'
   [calibration.calculate]
   save_debug_images = true
      [calibration.calculate.intrinsics]
      overwrite_intrinsics = false     # computed once per phone, then reused
      intrinsics_extension = 'mp4'     # gaitkit sets this to the extension it finds
      extract_every_N_sec = 0.5
      intrinsics_corners_nb = {corners}
      intrinsics_square_size = {square}
      show_detection_intrinsics = false
      [calibration.calculate.extrinsics]
      calculate_extrinsics = true      # redo every session (the phones move)
      extrinsics_method = 'board'
      extrinsics_extension = 'png'     # gaitkit extracts one still per camera
      show_reprojection_error = false
      moving_cameras = false
         [calibration.calculate.extrinsics.board]
         board_position = 'vertical'   # board held upright, turned about 45 deg so both phones see it
         extrinsics_corners_nb = {corners}
         extrinsics_square_size = {square}
         show_reprojection_error = false   # Pose2Sim reads this key here too; true opens a confirm window

[personAssociation]
   [personAssociation.single_person]
   likelihood_threshold_association = 0.3
   reproj_error_threshold_association = 20
   tracked_keypoint = 'Neck'

[triangulation]
reproj_error_threshold_triangulation = 15
likelihood_threshold_triangulation = 0.3
min_cameras_for_triangulation = 2
interp_if_gap_smaller_than = 20
interpolation = 'linear'
remove_incomplete_frames = false
sections_to_keep = 'all'
fill_large_gaps_with = 'nan'           # gaitkit interpolates and flags long gaps
show_interp_indices = true
make_c3d = false

[filtering]
reject_outliers = true
filter = true
type = 'butterworth'
display_figures = false
save_filt_plots = true
make_c3d = false
   [filtering.butterworth]
   cut_off_frequency = 6
   order = 4

[markerAugmentation]
feet_on_floor = false
make_c3d = false

[kinematics]
use_augmentation = true
use_simple_model = false
right_left_symmetry = true             # symmetric segment scaling only; joint motion asymmetry is still measured
default_height = {default_height}
remove_individual_scaling_setup = true
remove_individual_ik_setup = true

[logging]
use_custom_logging = false
"""

STEPS_TXT = """gaitkit session: what goes where
=================================

Camera A (side)  = cam01      Camera B (rear) = cam02
Board: {board_desc}

1. calibration/intrinsics/cam01/   the checkerboard clip from camera A (board moved and tilted slowly, about 30 s)
   calibration/intrinsics/cam02/   the same for camera B
   Only needed once per phone (and again if you change phone or lens). Copy the folders from an earlier session to reuse.

2. calibration/extrinsics/cam01/   a clip (or photo) from camera A where the board is held STILL for 3 s,
   calibration/extrinsics/cam02/   upright and turned about 45 deg so BOTH phones see all of it, from the SAME moment.
   Redo every session. The phones must not move after this.
   You can use the same calibration clip as step 1 if it contains a still moment visible to both phones.

3. videos/cam01_side.mp4           the walking clips (clap at the start, 30 s or more each)
   videos/cam02_rear.mp4           Names must sort in the same order as the camera folders.
   One trial per session folder. For several trials, make one session folder per trial and copy calibration/.

Then run:   gaitkit run {session}

Pose estimation downloads the RTMPose model on first use (needs internet), then runs offline.
"""


def init_session(session, board='letter', height='auto', op='R', speed=None, footwear=None, overwrite=False):
    session = Path(session)
    if board not in BOARDS:
        raise ValueError(f'board must be one of {list(BOARDS)}')
    b = BOARDS[board]
    for c in CAMS:
        (session / 'calibration' / 'intrinsics' / c).mkdir(parents=True, exist_ok=True)
        (session / 'calibration' / 'extrinsics' / c).mkdir(parents=True, exist_ok=True)
    (session / 'videos').mkdir(parents=True, exist_ok=True)
    cfg = session / 'Config.toml'
    if cfg.exists() and not overwrite:
        raise FileExistsError(f'{cfg} exists; use --overwrite to replace it.')
    h = 'auto' if height in (None, 'auto') else float(height)
    cfg.write_text(CONFIG_TEMPLATE.format(board_desc=b['desc'], corners=b['corners'], square=b['square'],
                                          height=repr(h) if h == 'auto' else h,
                                          default_height=1.75 if h == 'auto' else h))
    (session / 'README_STEPS.txt').write_text(STEPS_TXT.format(board_desc=b['desc'], session=session))
    meta = session / 'gaitkit.toml'
    meta.write_text('# gaitkit session settings (edit freely)\n'
                    f'operated_side = "{op}"\nside_cam = "cam01"\nrear_cam = "cam02"\nboard = "{board}"\n'
                    f'speed = "{speed or ""}"        # treadmill speed, e.g. "2.5 mph"; keep it the same every session\n'
                    f'footwear = "{footwear or ""}"  # e.g. "same running shoes" or "barefoot"\n')
    return cfg


def load_meta(session):
    import tomllib
    p = Path(session) / 'gaitkit.toml'
    if p.exists():
        with open(p, 'rb') as fh:
            return tomllib.load(fh)
    return {}


# ------------------------------------------------------------------ extrinsics still
def _find_ext_video(folder):
    vids = [p for p in sorted(Path(folder).iterdir()) if p.suffix in VIDEO_EXT] if Path(folder).exists() else []
    return vids[0] if vids else None


def extract_extrinsics_stills(session, board='letter', step_s=0.25, log=print):
    """For each cam with a video in calibration/extrinsics/<cam>/, save one PNG where the full board is
    detected. Prefers the time where both cameras see the board (middle of the longest common run)."""
    b = BOARDS[board]
    pattern = (b['corners'][1], b['corners'][0])           # OpenCV wants (cols, rows) of inner corners
    ext = Path(session) / 'calibration' / 'extrinsics'
    found = {}
    vids = {c: _find_ext_video(ext / c) for c in CAMS}
    if not any(vids.values()):
        return False
    for c, v in vids.items():
        if v is None:
            if not list((ext / c).glob('*.png')):
                raise FileNotFoundError(f'No still or video in {ext / c}')
            continue
        cap = cv2.VideoCapture(str(v))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        hits = {}
        for fi in range(0, n, max(1, int(step_s * fps))):
            cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
            ok, img = cap.read()
            if not ok:
                break
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            small = cv2.resize(g, None, fx=0.5, fy=0.5) if g.shape[0] > 1100 else g
            ok_c, _ = cv2.findChessboardCorners(small, pattern, flags=cv2.CALIB_CB_ADAPTIVE_THRESH + cv2.CALIB_CB_NORMALIZE_IMAGE + cv2.CALIB_CB_FAST_CHECK)
            if ok_c:
                hits[round(fi / fps / step_s)] = fi
        cap.release()
        found[c] = (v, hits)
        log(f'  {c}: board found in {len(hits)} sampled frames of {v.name}')
    common = sorted(set.intersection(*[set(h) for _, h in found.values()])) if len(found) == len(CAMS) else []
    for c, (v, hits) in found.items():
        if not hits:
            raise RuntimeError(f'Checkerboard ({b["desc"]}) not detected in the extrinsics clip for {c}. '
                               'Check the board size setting, lighting, and that the whole board is in view.')
        if common:
            runs, run = [], [common[0]]
            for t in common[1:]:
                if t == run[-1] + 1:
                    run.append(t)
                else:
                    runs.append(run); run = [t]
            runs.append(run)
            best = max(runs, key=len)
            t = best[len(best) // 2]
        else:
            ts = sorted(hits)
            t = ts[len(ts) // 2]
            log(f'  warning: no moment where both cameras see the board; using {c} at {t * step_s:.1f} s. '
                'The board must not move between the two chosen moments.')
        out = ext / c / f'{c}_ext.png'
        cap = cv2.VideoCapture(str(v))
        cap.set(cv2.CAP_PROP_POS_FRAMES, hits[t])
        ok, img = cap.read()
        cap.release()
        if not ok:
            raise RuntimeError(f'Could not re-read frame {hits[t]} of {v}')
        cv2.imwrite(str(out), img)
        # move the video aside so Pose2Sim reads only the still
        vid = _find_ext_video(ext / c)
        if vid is not None:
            keep = Path(session) / 'calibration' / 'extrinsics_source'
            keep.mkdir(exist_ok=True)
            shutil.move(str(vid), keep / f'{c}_{vid.name}')
        log(f'  {c}: saved {out.name} at {t * step_s:.1f} s')
    return True


def extract_intrinsics_frames(session, board='letter', every_s=0.5, max_frames=40, log=print):
    """Pose2Sim 0.10.49 cannot extract frames from an intrinsics video (bug in calibration.extract_frames:
    `Path(...).exists().stem`, silently swallowed). So gaitkit extracts PNGs with a detected board itself,
    keeps at most max_frames spread over the clip, and moves the video aside."""
    b = BOARDS[board]
    pattern = (b['corners'][1], b['corners'][0])
    did = False
    for c in CAMS:
        d = Path(session) / 'calibration' / 'intrinsics' / c
        vid = _find_ext_video(d)
        if vid is None:
            continue
        cap = cv2.VideoCapture(str(vid))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        good = []
        for fi in range(0, n, max(1, int(every_s * fps))):
            cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
            ok, img = cap.read()
            if not ok:
                break
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            small = cv2.resize(g, None, fx=0.5, fy=0.5) if g.shape[0] > 1100 else g
            if cv2.findChessboardCorners(small, pattern, flags=cv2.CALIB_CB_ADAPTIVE_THRESH + cv2.CALIB_CB_NORMALIZE_IMAGE + cv2.CALIB_CB_FAST_CHECK)[0]:
                good.append(fi)
        if len(good) > max_frames:
            good = [good[int(i)] for i in np.linspace(0, len(good) - 1, max_frames)]
        for k, fi in enumerate(good):
            cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
            ok, img = cap.read()
            if ok:
                cv2.imwrite(str(d / f'{c}_{k:03d}.png'), img)
        cap.release()
        keep = Path(session) / 'calibration' / 'intrinsics_source'
        keep.mkdir(exist_ok=True)
        shutil.move(str(vid), keep / f'{c}_{vid.name}')
        log(f'  {c}: {len(good)} intrinsics frames with the board extracted from {vid.name}')
        if len(good) < 10:
            log(f'  warning: only {len(good)} usable board views for {c}; aim for 10+ (move and tilt the board more, closer to the phone).')
        if not good:
            raise RuntimeError(f'Checkerboard ({b["desc"]}) not found in the intrinsics clip for {c}. Check --board and lighting.')
        did = True
    return did


def intrinsics_extension(session):
    exts = set()
    for c in CAMS:
        for p in (Path(session) / 'calibration' / 'intrinsics' / c).glob('*'):
            if p.is_file() and p.suffix and not p.name.startswith('.'):
                exts.add(p.suffix.lstrip('.'))
    for e in ('png', 'jpg', 'jpeg', 'JPG', 'PNG'):
        if e in exts:
            return e
    vid = [e for e in exts if '.' + e in VIDEO_EXT]
    if vid:
        return vid[0]
    for e in ():
        if e in exts:
            return e
    return None


# ------------------------------------------------------------------ outputs
def find_outputs(session):
    s = Path(session)
    p3d = s / 'pose-3d'
    trcs = sorted(p3d.glob('*.trc')) if p3d.exists() else []
    plain = [t for t in trcs if '_LSTM' not in t.name and '_scaling' not in t.name]
    filt = [t for t in plain if '_filt' in t.name]
    trc = (filt or plain or [None])[0]
    mots = sorted((s / 'kinematics').glob('*.mot')) if (s / 'kinematics').exists() else []
    mot = mots[0] if mots else None
    calib = sorted((s / 'calibration').glob('Calib*.toml')) if (s / 'calibration').exists() else []
    return dict(trc=trc, mot=mot, calib=calib[0] if calib else None)


def cam_json_dir(session, cam):
    """Best JSON folder for a camera and how it is numbered."""
    s = Path(session)
    for sub, numbering in (('pose-associated', 'synced'), ('pose-sync', 'synced'), ('pose', 'video')):
        d = s / sub
        if d.exists():
            m = [p for p in sorted(d.iterdir()) if p.is_dir() and p.name.startswith(cam) and p.name.endswith('_json')]
            if m:
                return m[0], numbering
    return None, None


def cam_video(session, cam):
    v = [p for p in sorted((Path(session) / 'videos').glob(f'{cam}*')) if p.suffix in VIDEO_EXT]
    return v[0] if v else None


def camera_offset(session, cam):
    """Sync offset (video frame = synced frame + offset) by matching file contents of pose/ vs pose-sync/."""
    s = Path(session)
    raw = [p for p in (s / 'pose').glob(f'{cam}*_json')] if (s / 'pose').exists() else []
    syn = [p for p in (s / 'pose-sync').glob(f'{cam}*_json')] if (s / 'pose-sync').exists() else []
    if not raw or not syn:
        return 0
    def num(p): return int(re.findall(r'\d+', p.stem)[-1])
    raw_h = {}
    for p in raw[0].glob('*.json'):
        raw_h.setdefault(hashlib.md5(p.read_bytes()).hexdigest(), []).append(num(p))
    votes = {}
    for p in sorted(syn[0].glob('*.json'), key=num)[:400]:
        for rn in raw_h.get(hashlib.md5(p.read_bytes()).hexdigest(), []):
            votes[rn - num(p)] = votes.get(rn - num(p), 0) + 1
    if not votes:
        logging.warning(f'Could not determine the sync offset for {cam}; assuming 0.')
        return 0
    return max(votes, key=votes.get)


# ------------------------------------------------------------------ runner
def _done(session):
    s = Path(session)
    def any_json(d): return d.exists() and any(d.rglob('*.json'))
    o = find_outputs(s)
    trcs = list((s / 'pose-3d').glob('*.trc')) if (s / 'pose-3d').exists() else []
    return {
        'calibration': o['calib'] is not None,
        'poseEstimation': any_json(s / 'pose'),
        'synchronization': any_json(s / 'pose-sync'),
        'personAssociation': any_json(s / 'pose-associated'),
        'triangulation': any('_filt' not in t.name and '_LSTM' not in t.name for t in trcs),
        'filtering': any('_filt' in t.name and '_LSTM' not in t.name for t in trcs),
        'markerAugmentation': any('_LSTM' in t.name for t in trcs),
        'kinematics': o['mot'] is not None,
    }


STEP_HELP = {
    'calibration': 'Check the checkerboard clips (calibration/intrinsics/<cam>, calibration/extrinsics/<cam>) and --board size. '
                   'See calibration/ debug images.',
    'poseEstimation': 'Needs internet on first run to download the RTMPose model. Check the clips in videos/ open in a player.',
    'synchronization': 'Clap clearly at the start of each clip, with the hands visible to both phones.',
    'personAssociation': 'Usually a calibration problem, or another person/reflection in view.',
    'triangulation': 'Usually a calibration problem (reprojection error too high). Redo the extrinsics still.',
    'filtering': 'Rare; see logs.txt.',
    'markerAugmentation': 'Rare; set use_augmentation = false in Config.toml to skip.',
    'kinematics': 'OpenSim is needed (conda install -c opensim-org opensim). gaitkit falls back to planar angles if this fails.',
}
ORDER = ['calibration', 'poseEstimation', 'synchronization', 'personAssociation', 'triangulation', 'filtering',
         'markerAugmentation', 'kinematics']


def patch_pose2sim():
    """Work around Pose2Sim 0.10.49 calibration.findCorners: with show=False and objp given, it returns only
    the image points while calibrate_extrinsics unpacks (imgp, objp). Idempotent."""
    from Pose2Sim import calibration as cal
    if getattr(cal.findCorners, '_gaitkit', False):
        return
    orig = cal.findCorners

    def findCorners(img_path, corner_nb, objp=[], show=True):
        r = orig(img_path, corner_nb, objp=objp, show=show)
        if not show and len(objp) > 0 and not isinstance(r, tuple):
            if len(r) == 0:
                raise RuntimeError(f'Checkerboard not found in {img_path}. Make sure the whole board is visible to this camera.')
            return r, np.asarray(objp)
        return r
    findCorners._gaitkit = True
    cal.findCorners = findCorners


def run_pose2sim(session, board='letter', force=False, log=print):
    from Pose2Sim import Pose2Sim
    patch_pose2sim()
    import tomllib
    session = Path(session).resolve()
    if not (session / 'Config.toml').exists():
        raise FileNotFoundError(f'No Config.toml in {session}. Run: gaitkit init {session}')
    vids = [p for p in (session / 'videos').glob('*') if p.suffix in VIDEO_EXT]
    if len(vids) != 2:
        raise FileNotFoundError(f'Expected 2 walking videos in {session / "videos"}, found {len(vids)}.')
    with open(session / 'Config.toml', 'rb') as fh:
        cfg = tomllib.load(fh)
    use_aug = cfg.get('kinematics', {}).get('use_augmentation', True)
    override = {'project': {'project_dir': str(session)}}
    ie = intrinsics_extension(session)
    if ie:
        override['calibration'] = {'calculate': {'intrinsics': {'intrinsics_extension': ie}}}
    done = _done(session)
    for step in ORDER:
        if step == 'markerAugmentation' and not use_aug:
            continue
        if done.get(step) and not force:
            log(f'[skip] {step}: outputs already exist (use --force to redo)')
            continue
        if step == 'calibration':
            extract_intrinsics_frames(session, board, log=log)
            if extract_extrinsics_stills(session, board, log=log):
                log('  extrinsics stills extracted')
            ie = intrinsics_extension(session)
            if ie:
                override['calibration'] = {'calculate': {'intrinsics': {'intrinsics_extension': ie}}}
        log(f'[run ] {step}')
        try:
            getattr(Pose2Sim, step)(override)
        except Exception as e:
            if step == 'kinematics':
                log(f'[warn] kinematics failed ({type(e).__name__}: {e}). Continuing with planar angles. {STEP_HELP[step]}')
                break
            raise RuntimeError(f'Pose2Sim step "{step}" failed: {type(e).__name__}: {e}\nHint: {STEP_HELP[step]}') from e
    return find_outputs(session)
