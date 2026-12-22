"""Film a synthetic walker with two virtual cameras about 90 degrees apart, then rebuild it in 3D from the 2D points alone."""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'walking'), str(ROOT / 'gaitkit')]
from gaitkit.analysis import read_trc  # noqa: E402
from recon3d import IDX, NAMES, SWAP  # noqa: E402

H = 1.78


def xyz(p):
    t = read_trc(p)
    m = t['markers'] if 'markers' in t else t
    return np.stack([np.asarray(m[n]) if n in m else np.full((len(next(iter(m.values()))), 3), np.nan) for n in NAMES], 1)


@pytest.fixture(scope='module')
def rebuilt(tmp_path_factory):
    d = tmp_path_factory.mktemp('recon')
    subprocess.run([sys.executable, ROOT / 'gaitkit/tools/make_synthetic.py', d / 'syn', '--faults', 'R', '--duration', '14', '--no-video'], check=True, capture_output=True)
    X = xyz(next((d / 'syn').rglob('*.trc')))
    have = ~np.isnan(X).any((0, 2)); rng = np.random.default_rng(0)
    c = np.nanmean(X[:, have], (0, 1))
    K = {'side': 2700., 'rear': 1600.}
    eye = {'side': c + [0.3, 0.1, 6.5], 'rear': c + [-3.2, 0.3, 0.1]}
    for cam in K:
        z = c - eye[cam]; z = z / np.linalg.norm(z); x = np.cross(z, [0, 1, 0]); x /= np.linalg.norm(x); y = np.cross(z, x)
        P = (np.nan_to_num(X) - eye[cam]) @ np.stack([x, y, z]).T
        kp = P[..., :2] / P[..., 2:] * K[cam] + [540, 960] + rng.normal(0, 1.5, P[..., :2].shape)
        sc = np.where(have, 0.9, 0.0) * np.ones(kp.shape[:2])
        if cam == 'side':                                    # the pose model swaps left and right in 15% of side frames
            bad = rng.random(len(kp)) < 0.15; kp[bad] = kp[bad][:, SWAP]
        np.savez(d / f'{cam}.npz', kp=kp.astype(np.float32), sc=sc.astype(np.float32))
    json.dump({k: dict(K=[[f, 0, 540], [0, f, 960], [0, 0, 1]], dist=[0] * 5) for k, f in K.items()}, open(d / 'intr.json', 'w'))
    r = subprocess.run([sys.executable, ROOT / 'walking/recon3d.py', d / 'side.npz', d / 'rear.npz', d / 'intr.json', str(d / 'out'), str(H)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return X, xyz(d / 'out.trc'), json.load(open(d / 'out_calib.json')), have


def test_camera_angle_and_swaps(rebuilt):
    _, _, cal, _ = rebuilt
    assert 80 < cal['cam_angle_deg'] < 100
    assert 0.10 < cal['swap_frac'] < 0.20
    assert cal['median_err_px'] < 4


def test_shape_matches_truth(rebuilt):
    X, Y, _, have = rebuilt
    n = min(len(X), len(Y)); J = [i for i in np.where(have)[0]]
    A, B = X[:n, J].reshape(-1, 3), Y[:n, J].reshape(-1, 3)
    ok = ~np.isnan(A).any(1) & ~np.isnan(B).any(1); A, B = A[ok], B[ok]
    assert ok.mean() > 0.95
    a, b = A - A.mean(0), B - B.mean(0)                       # best similarity transform, reflection not allowed
    U, S, Vt = np.linalg.svd(b.T @ a); D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    s = np.trace(np.diag(S) @ D) / (b ** 2).sum()
    err = np.linalg.norm(b @ (U @ D @ Vt) * s - a, axis=1)
    assert np.median(err) < 0.02, np.median(err)              # 2 cm


def test_scale_and_axes(rebuilt):
    _, Y, _, _ = rebuilt
    seg = lambda a, b: np.nanmedian(np.linalg.norm(Y[:, IDX[a]] - Y[:, IDX[b]], axis=1))
    assert abs(seg('RHip', 'RKnee') + seg('RKnee', 'RAnkle') - 0.491 * H) < 0.02
    assert np.nanmedian(Y[:, IDX['RHip'], 2] - Y[:, IDX['LHip'], 2]) > 0       # Z points right
    assert np.nanmedian(Y[:, IDX['RHip'], 1] - Y[:, IDX['RAnkle'], 1]) > 0.5   # Y points up
