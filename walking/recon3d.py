"""Two-camera 3D reconstruction from synchronized 2D keypoints, self-calibrated from the body.

1. Undistort keypoints with each phone's lens calibration (intrinsics.json).
2. Relative pose (R, t direction) from the essential matrix on confident body keypoints (RANSAC), then refined by
   bundle adjustment over a subset of frames.
3. Per frame, fix left/right label swaps in the side view by picking the labelling with the lower reprojection error.
4. Triangulate every joint (confidence-weighted DLT), reject points with large reprojection error.
5. Metric scale from height (leg length = 0.491 x height, Winter anthropometry); board-free.
6. Axes: Y up = normal of the belt plane (lowest foot points), X = walking direction (heel->toe), Z = right.
Writes <out>.trc (metres, Halpe-26 marker names) and <out>_json_{side,rear}/ OpenPose-style JSON (L/R corrected).
"""
import json, os, sys
import numpy as np, cv2
from scipy.optimize import least_squares
from scipy.signal import savgol_filter

NAMES = ['Nose', 'LEye', 'REye', 'LEar', 'REar', 'LShoulder', 'RShoulder', 'LElbow', 'RElbow', 'LWrist', 'RWrist', 'LHip',
         'RHip', 'LKnee', 'RKnee', 'LAnkle', 'RAnkle', 'Head', 'Neck', 'Hip', 'LBigToe', 'RBigToe', 'LSmallToe', 'RSmallToe',
         'LHeel', 'RHeel']
IDX = {n: i for i, n in enumerate(NAMES)}
SWAP = list(range(26))
for n in NAMES:
    if n[0] in 'LR' and n[1].isupper():
        SWAP[IDX[n]] = IDX[('R' if n[0] == 'L' else 'L') + n[1:]]
SWAP = np.array(SWAP)
LOWER = [IDX[n] for n in ('LHip', 'RHip', 'LKnee', 'RKnee', 'LAnkle', 'RAnkle', 'LHeel', 'RHeel', 'LBigToe', 'RBigToe',
                          'LSmallToe', 'RSmallToe')]


def load(npz):
    d = np.load(npz)
    return d['kp'].astype(float), d['sc'].astype(float)


def undist(kp, K, dist):
    sh = kp.shape
    p = cv2.undistortPoints(kp.reshape(-1, 1, 2).astype(np.float64), K, dist).reshape(sh)
    return p  # normalized coordinates


def tri(P0, P1, x0, x1, w0, w1):
    """DLT for many points. x*: (M,2) normalized, P*: 3x4."""
    A = np.stack([w0[:, None] * (x0[:, [0]] * P0[2] - P0[0]), w0[:, None] * (x0[:, [1]] * P0[2] - P0[1]),
                  w1[:, None] * (x1[:, [0]] * P1[2] - P1[0]), w1[:, None] * (x1[:, [1]] * P1[2] - P1[1])], 1)
    _, _, Vt = np.linalg.svd(A)
    X = Vt[:, -1]
    return X[:, :3] / X[:, 3:4]


def proj(P, X):
    h = X @ P[:, :3].T + P[:, 3]
    return h[:, :2] / h[:, 2:3]


def rodr(r):
    return cv2.Rodrigues(np.asarray(r, float))[0]


FOCAL_PRIOR_SD = 0.15


cv2.setRNGSeed(0)


def main(side_npz, rear_npz, intr_json, out, height, fixed=None):
    I = json.load(open(intr_json))
    Ks, ds = np.array(I['side']['K']), np.array(I['side']['dist'])
    Kr, dr = np.array(I['rear']['K']), np.array(I['rear']['dist'])
    kps, scs = load(side_npz)
    kpr, scr = load(rear_npz)
    N = min(len(kps), len(kpr))
    kps, scs, kpr, scr = kps[:N], scs[:N], kpr[:N], scr[:N]
    xs, xr = undist(np.nan_to_num(kps), Ks, ds), undist(np.nan_to_num(kpr), Kr, dr)
    fs, fr = Ks[0, 0], Kr[0, 0]

    if fixed is not None:
        FX = json.load(open(fixed))
    # --- 2. essential matrix from confident points (all joints; swaps are RANSAC outliers)
    m = (scs > 0.7) & (scr > 0.7)
    fr_idx = np.arange(N)[::2]
    sel = m[fr_idx]
    a = xs[fr_idx][sel]; b = xr[fr_idx][sel]
    E, inl = cv2.findEssentialMat(a, b, np.eye(3), method=cv2.RANSAC, prob=0.999, threshold=4.0 / np.sqrt(fs * fr))
    _, R, t, _ = cv2.recoverPose(E, a, b, np.eye(3), mask=inl.copy())
    print(f'essential: {int(inl.sum())}/{len(a)} inliers')

    # --- 3+4 helper: triangulate a frame with optional side swap, return X, err(px)
    def solve(R, t, swap_side, frames):
        P0 = np.hstack([np.eye(3), np.zeros((3, 1))]); P1 = np.hstack([R, t.reshape(3, 1)])
        A = xs[frames][:, SWAP] if swap_side else xs[frames]
        Ws = scs[frames][:, SWAP] if swap_side else scs[frames]
        Bx, Wr = xr[frames], scr[frames]
        X = tri(P0, P1, A.reshape(-1, 2), Bx.reshape(-1, 2), Ws.ravel(), Wr.ravel())
        e = np.linalg.norm(proj(P0, X) - A.reshape(-1, 2), axis=1) * fs + np.linalg.norm(proj(P1, X) - Bx.reshape(-1, 2), axis=1) * fr
        return X.reshape(len(frames), 26, 3), (e / 2).reshape(len(frames), 26)

    # --- bundle adjustment of R,t on a frame subset (non-swapped labelling chosen per frame)
    sub = np.arange(0, N, 6)

    def pick_swaps(R, t, frames):
        _, e0 = solve(R, t, False, frames); _, e1 = solve(R, t, True, frames)
        lw0 = np.nanmedian(e0[:, LOWER], 1); lw1 = np.nanmedian(e1[:, LOWER], 1)
        return lw1 < lw0

    sw = pick_swaps(R, t, sub)
    A = np.where(sw[:, None, None], xs[sub][:, SWAP], xs[sub]); Wa = np.where(sw[:, None], scs[sub][:, SWAP], scs[sub])
    B, Wb = xr[sub], scr[sub]
    good = (Wa > 0.6) & (Wb > 0.6)
    a2, b2 = A[good], B[good]
    X0, _ = solve(R, t, False, sub)  # rough init
    P0 = np.hstack([np.eye(3), np.zeros((3, 1))])
    Xi = tri(P0, np.hstack([R, t]), a2, b2, np.ones(len(a2)), np.ones(len(a2)))
    rv0 = cv2.Rodrigues(R)[0].ravel()
    tt = t.ravel() / np.linalg.norm(t)
    th0, ph0 = np.arccos(np.clip(tt[2], -1, 1)), np.arctan2(tt[1], tt[0])

    NP = 7  # rotation(3), translation direction(2), log focal corrections side/rear(2)

    def resid(p):
        Rm = rodr(p[:3]); tv = np.array([np.sin(p[3]) * np.cos(p[4]), np.sin(p[3]) * np.sin(p[4]), np.cos(p[3])])
        X = p[NP:].reshape(-1, 3)
        r0 = (proj(P0, X) - np.exp(p[5]) * a2) * fs; r1 = (proj(np.hstack([Rm, tv.reshape(3, 1)]), X) - np.exp(p[6]) * b2) * fr
        prior = np.array([p[5], p[6]]) / FOCAL_PRIOR_SD * 3
        return np.r_[r0.ravel(), r1.ravel(), prior]

    p0 = np.r_[rv0, th0, ph0, 0.0, 0.0, Xi.ravel()]
    from scipy.sparse import lil_matrix
    M = len(a2); J = lil_matrix((4 * M + 2, len(p0)), dtype=int)
    for k in range(M):
        for r in (2 * k, 2 * k + 1):
            J[r, NP + 3 * k:NP + 3 + 3 * k] = 1; J[r, 5] = 1
        for r in (2 * M + 2 * k, 2 * M + 2 * k + 1):
            J[r, :5] = 1; J[r, 6] = 1; J[r, NP + 3 * k:NP + 3 + 3 * k] = 1
    J[4 * M, 5] = 1; J[4 * M + 1, 6] = 1
    sol = least_squares(resid, p0, jac_sparsity=J, loss='huber', f_scale=4.0, x_scale='jac', max_nfev=60, method='trf')
    R = rodr(sol.x[:3]); th, ph = sol.x[3], sol.x[4]
    t = np.array([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)]).reshape(3, 1)
    gs, gr = np.exp(sol.x[5]), np.exp(sol.x[6])
    print(f'focal refined: side {fs / gs:.0f}px (from {fs:.0f}), rear {fr / gr:.0f}px (from {fr:.0f})')
    xs[:] = xs * gs; xr[:] = xr * gr; fs, fr = fs / gs, fr / gr
    if fixed is not None:
        R = np.array(FX['R']); t = np.array(FX['t']).reshape(3, 1)
        print('using fixed pooled calibration')
    rr = sol.fun[:-2].reshape(-1, 2); print('BA median reprojection px: %.2f' % np.median(np.linalg.norm(rr, axis=1)))
    ang = np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))
    print('angle between cameras: %.1f deg' % ang)

    # --- triangulate all frames with per-frame swap choice
    allf = np.arange(N)
    X0, e0 = solve(R, t, False, allf); X1, e1 = solve(R, t, True, allf)
    lw0, lw1 = np.nanmedian(e0[:, LOWER], 1), np.nanmedian(e1[:, LOWER], 1)
    swap = lw1 < lw0
    X = np.where(swap[:, None, None], X1, X0); err = np.where(swap[:, None], e1, e0)
    conf = np.minimum(np.where(swap[:, None], scs[:, SWAP], scs), scr)
    print(f'side-view L/R swaps fixed in {swap.mean() * 100:.1f}% of frames; median joint error {np.nanmedian(err):.1f}px')
    bad = (err > 25) | (conf < 0.35)
    X[bad] = np.nan

    # --- 6. axes
    feet = X[:, [IDX[n] for n in ('LHeel', 'RHeel', 'LBigToe', 'RBigToe', 'LSmallToe', 'RSmallToe')]].reshape(-1, 3)
    feet = feet[~np.isnan(feet).any(1)]
    mid = X[:, IDX['Hip']]; neck = X[:, IDX['Neck']]
    upg = np.nanmedian(neck - mid, 0); upg /= np.linalg.norm(upg)
    # lowest foot points along rough up -> plane fit
    h = feet @ upg; low = feet[h < np.percentile(h, 25)]
    c = low.mean(0); _, _, Vt = np.linalg.svd(low - c); n = Vt[-1]
    up = n if n @ upg > 0 else -n
    fwd = np.nanmedian(np.r_[X[:, IDX['LBigToe']] - X[:, IDX['LHeel']], X[:, IDX['RBigToe']] - X[:, IDX['RHeel']]], 0)
    fwd -= (fwd @ up) * up; fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, up)
    # check right: RHip should be on +right side
    if np.nanmedian((X[:, IDX['RHip']] - X[:, IDX['LHip']]) @ right) < 0:
        print('warning: right axis flipped by hip check; using hips to define right')
        rv = np.nanmedian(X[:, IDX['RHip']] - X[:, IDX['LHip']], 0); rv -= (rv @ up) * up; right = rv / np.linalg.norm(rv)
        fwd = np.cross(up, right)
    Rw = np.vstack([fwd, up, right])  # rows: X fwd, Y up, Z right
    Xw = (X - c) @ Rw.T

    # --- 5. scale from height
    def seg(a, b): return np.linalg.norm(Xw[:, IDX[a]] - Xw[:, IDX[b]], axis=1)
    leg = np.nanmedian(np.r_[seg('LHip', 'LKnee') + seg('LKnee', 'LAnkle'), seg('RHip', 'RKnee') + seg('RKnee', 'RAnkle')])
    s = 0.491 * height / leg if fixed is None or 'scale_leg' not in FX else 0.491 * height / FX['scale_leg']
    Xw *= s
    head_h = np.nanpercentile(Xw[:, IDX['Head'], 1] - np.fmin(Xw[:, IDX['LHeel'], 1], Xw[:, IDX['RHeel'], 1]), 90)
    print(f'scale set from height {height:.2f} m; check: head-top to heel height in gait (90th pct) = {head_h:.2f} m')
    for nm in (('LHip', 'LKnee'), ('RHip', 'RKnee'), ('LKnee', 'LAnkle'), ('RKnee', 'RAnkle'), ('LHeel', 'LBigToe'), ('RHeel', 'RBigToe')):
        print(f'  {nm[0]}-{nm[1]}: {np.nanmedian(seg(*nm)) * 100:.1f} cm (IQR {np.subtract(*np.nanpercentile(seg(*nm), [75, 25])) * 100:.1f})')

    # light smoothing (Savitzky-Golay over ~0.2 s), keep NaNs
    Xs = Xw.copy()
    for j in range(26):
        for k in range(3):
            v = Xw[:, j, k]; ok = ~np.isnan(v)
            if ok.sum() > 20:
                vi = np.interp(np.arange(N), np.arange(N)[ok], v[ok]); vs = savgol_filter(vi, 7, 2); vs[~ok] = np.nan; Xs[:, j, k] = vs

    # --- write TRC
    fps = 30.0
    with open(out + '.trc', 'w') as f:
        f.write(f'PathFileType\t4\t(X/Y/Z)\t{os.path.basename(out)}.trc\n')
        f.write('DataRate\tCameraRate\tNumFrames\tNumMarkers\tUnits\tOrigDataRate\tOrigDataStartFrame\tOrigNumFrames\n')
        f.write(f'{fps:.0f}\t{fps:.0f}\t{N}\t26\tm\t{fps:.0f}\t1\t{N}\n')
        f.write('Frame#\tTime\t' + '\t\t\t'.join(NAMES) + '\t\t\n')
        f.write('\t\t' + '\t'.join(f'X{i + 1}\tY{i + 1}\tZ{i + 1}' for i in range(26)) + '\n\n')
        for i in range(N):
            f.write(f'{i + 1}\t{i / fps:.4f}\t' + '\t'.join('NaN' if np.isnan(v) else f'{v:.5f}' for v in Xs[i].ravel()) + '\n')
    # --- write corrected 2D JSON for the overlays (frame numbering = TRC Frame# - 1)
    for cam, kp, sc, sw_ in (('side', kps, scs, swap), ('rear', kpr, scr, np.zeros(N, bool))):
        d = out + f'_json_{cam}'; os.makedirs(d, exist_ok=True)
        for i in range(N):
            k = kp[i][SWAP] if sw_[i] else kp[i]; c_ = sc[i][SWAP] if sw_[i] else sc[i]
            arr = np.c_[np.nan_to_num(k), c_].ravel().tolist()
            json.dump({'version': 1.3, 'people': [{'person_id': [-1], 'pose_keypoints_2d': arr}]}, open(f'{d}/{cam}_{i:06d}.json', 'w'))
    json.dump(dict(R=R.tolist(), t=t.ravel().tolist(), scale=s, world_rot=Rw.tolist(), origin=c.tolist(), swap_frac=float(swap.mean()),
                   median_err_px=float(np.nanmedian(err)), cam_angle_deg=float(ang), leg_len_model=float(leg)),
              open(out + '_calib.json', 'w'), indent=1)
    print('wrote', out + '.trc')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5]), sys.argv[6] if len(sys.argv) > 6 else None)
