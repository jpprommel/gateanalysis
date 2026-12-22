"""Overlay video, frame alignment, person selection, report.html and session init."""
import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import cv2
import numpy as np
import pytest

from gaitkit.pose2sim_project import BOARDS, camera_offset, init_session
from gaitkit.render import PersonPicker

from conftest import analyze, make_session  # noqa: F401

# A report may name the side examined and nothing else about the person.
PHI_WORDS = ['patient name', 'date of birth', 'surgery date', 'diagnosed with', 'medical record']


def _codec(p):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=codec_name,pix_fmt',
                        '-of', 'json', str(p)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)['streams'][0]


def _frame(path, n):
    c = cv2.VideoCapture(str(path))
    c.set(cv2.CAP_PROP_POS_FRAMES, n)
    ok, f = c.read()
    c.release()
    assert ok, (path, n)
    return f


def test_overlays_are_h264(video_session):
    s, res, log = video_session
    for name in ('overlay_side.mp4', 'overlay_rear.mp4'):
        st = _codec(s / 'report' / name)
        assert st['codec_name'] == 'h264' and st['pix_fmt'] == 'yuv420p', st


def test_sync_offsets_are_detected(video_session):
    s, _, log = video_session
    assert camera_offset(s, 'cam01') == 0
    assert camera_offset(s, 'cam02') == 37
    assert 'offset 37' in log


def test_rear_overlay_shows_the_matching_video_frame(video_session):
    """Overlay frame k must sit on video frame (TRC Frame# k + 37); the neighbours 37 frames off must match worse."""
    s, res, _ = video_session
    from gaitkit.analysis import read_trc
    first = int(read_trc(next((s / 'pose-3d').glob('*.trc')))['frames'][0])      # first TRC Frame#
    k = 150
    ov = _frame(s / 'report' / 'overlay_rear.mp4', k)
    H = ov.shape[0]

    def diff(v):
        src = _frame(s / 'videos' / 'cam02_rear.mp4', v)
        src = cv2.resize(src, (int(round(src.shape[1] * H / src.shape[0] / 2) * 2), H))
        a, b = ov[60:, :src.shape[1]].astype(float), src[60:].astype(float)
        return np.mean(np.abs(a - b))
    right = first + k + 37
    cands = list(range(right - 6, right + 7)) + [right - 37]
    d = {v: diff(v) for v in cands}
    assert min(d, key=d.get) == right, d


def test_person_picker_ignores_bystanders_and_empty_frames(video_session):
    s, _, _ = video_session
    raw, assoc = s / 'pose' / 'cam01_side_json', s / 'pose-associated' / 'cam01_side_json'
    picker, checked, empties = PersonPicker(), 0, 0
    for p in sorted(raw.glob('*.json'))[:400]:
        v = int(re.findall(r'\d+', p.stem)[-1])
        people = json.loads(p.read_text())['people']
        got = picker.pick(people)
        if not people:
            assert got is None
            empties += 1
            continue
        a = assoc / f'cam01_side_{v:06d}.json'          # side offset is 0 so numbers match
        if not a.exists():
            continue
        me = np.asarray(json.loads(a.read_text())['people'][0]['pose_keypoints_2d']).reshape(-1, 3)
        assert np.allclose(got[:, :2], me[:, :2]), p.name
        checked += 1
    assert checked > 300 and empties > 10


def test_render_from_raw_json_with_bystanders(video_session, tmp_path):
    s, _, _ = video_session
    from gaitkit import cli
    out = tmp_path / 'raw'
    cli.main(['analyze', '--trc', str(next((s / 'pose-3d').glob('*.trc'))), '--side-video', str(s / 'videos' / 'cam01_side.mp4'),
              '--side-json', str(s / 'pose' / 'cam01_side_json'), '--json-numbering', 'video', '--side-offset', '0',
              '--out', str(out), '--max-frames', '120', '--op', 'R'])
    assert (out / 'overlay_side.mp4').exists() and (out / 'report.html').exists()


def test_report_html_is_complete_self_contained_and_phi_free(video_session):
    s, res, _ = video_session
    html = (s / 'report' / 'report.html').read_text()
    for h in ('Focus areas, ranked', 'Your walking, with the tracked skeleton', 'Joint angles across one stride', 'Numbers', 'Limits'):
        assert h in html, h
    assert 'hypotheses from video, not diagnoses' in html
    assert 'physical therapist' in html
    assert html.count('<video') == 2 and 'overlay_side.mp4' in html and 'overlay_rear.mp4' in html
    assert html.count('src="data:image/png;base64,') == 2
    assert not re.search(r'(src|href)="https?://', html), 'report must work offline'
    assert 'Operated side: <b>R</b>' in html
    low = html.lower()
    for w in PHI_WORDS:
        assert w.lower() not in low, f'PHI-like word in report: {w}'
    for i, it in enumerate(res['recommendations']['items'][:3], 1):
        assert f'{i}. ' in html and 'confidence:' in html


def test_embed_makes_a_single_file_report(video_session, tmp_path):
    s, _, _ = video_session
    d = tmp_path / 'emb'
    shutil.copytree(s, d, ignore=shutil.ignore_patterns('report'))
    from gaitkit import cli
    cli.main(['analyze', str(d), '--embed', '--max-frames', '120'])
    html = (d / 'report' / 'report.html').read_text()
    assert 'src="data:video/mp4;base64,' in html


@pytest.mark.parametrize('board', ['letter', 'tabloid'])
def test_init_writes_a_config_pose2sim_accepts(tmp_path, board):
    pytest.importorskip('Pose2Sim', reason='needs Pose2Sim installed')
    from Pose2Sim.Pose2Sim import read_config_files
    sess = tmp_path / board
    cfg = init_session(sess, board=board, op='R')
    t = tomllib.loads(cfg.read_text())
    assert t['calibration']['calculate']['intrinsics']['intrinsics_corners_nb'] == BOARDS[board]['corners']
    assert t['calibration']['calculate']['intrinsics']['intrinsics_square_size'] == BOARDS[board]['square']
    assert 'body_with_feet' in str(t['pose']['pose_model']).lower() or 'halpe' in str(t['pose']['pose_model']).lower()
    level, dicts = read_config_files(str(sess))
    assert dicts and dicts[0]['calibration']['calculate']['intrinsics']['intrinsics_corners_nb'] == BOARDS[board]['corners']
    meta = tomllib.loads((sess / 'gaitkit.toml').read_text())
    assert meta['board'] == board and meta['operated_side'] == 'R'
    with pytest.raises(FileExistsError):
        init_session(sess, board=board)


def test_red_flags_follow_the_planted_faults(sess_dir):
    """Faulted leg: red at push-off (ankle) and late stance (hip). Clean walk: almost never red."""
    import numpy as np
    from gaitkit.render import THRESH
    from conftest import analyze, make_session
    for name, faults in (('flagsR', 'R'), ('flagsNone', 'none')):
        s = make_session(sess_dir / name, '--faults', faults, '--duration', '15', '--no-video')
        code, res, log = analyze(s, '--no-video')
        assert code == 0, log
        c = np.load(s / 'report' / 'curves.npz')
        ph = c['R_phase']
        red = {j: np.abs(c['R_devself_' + j]) > THRESH[j] for j in ('hip', 'knee', 'ankle')}
        if faults == 'R':
            push = (ph > 58) & (ph < 68)
            late = (ph > 40) & (ph < 50)
            assert red['ankle'][push].mean() > 0.5
            assert red['hip'][late].mean() > 0.5
            assert red['knee'].mean() < 0.02            # knee was not faulted
        else:
            for j in red:
                assert red[j][np.isfinite(ph)].mean() < 0.02, j
