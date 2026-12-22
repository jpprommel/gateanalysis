"""Right-minus-left from two body models (Pose2Sim's and OpenCap's) on the same 3D points. Writes opencap/opencap_comparison.json.
Agreement shows a result does not depend on the body model. It does not check the camera tracking, which both share."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from session import ROOT, load, walks  # noqa: E402

K = ['hip_ext', 'knee_load', 'knee_swing', 'ankle_df', 'ankle_pf', 'fpa', 'stance']
JOINTS = dict(subtalar='subtalar_angle', hiprot='hip_rotation', hipadd='hip_adduction')


def mot(p):
    L = open(p).read().splitlines()
    i = [k for k, l in enumerate(L) if l.strip().lower() == 'endheader'][0]
    c = L[i + 1].split('\t'); d = np.loadtxt(L[i + 2:])
    return {n: d[:, j] for j, n in enumerate(c)}


W = walks(load())
out = dict(walks=W, per_walk={}, summary={})
for w in W:
    a = json.load(open(ROOT / f'reports/{w}/results.json'))['metrics']
    b = json.load(open(ROOT / f'reports_opencap/{w}/results.json'))['metrics']
    cv = np.load(ROOT / f'reports/{w}/curves.npz')
    M, P = mot(ROOT / f'opencap/{w}/{w}.mot'), mot(ROOT / f'ik/{w}/kinematics/{w}.mot')
    extra = {}
    for s in 'RL':
        def stance(arr):                      # mean over 10 to 40% of every stride
            return float(np.mean([arr[int(x + 0.10 * (y - x)):int(x + 0.40 * (y - x))].mean() for x, y in cv[f'{s}_bounds']]))
        extra[s] = {f'{n}_{tag}': stance(D[f'{j}_{s.lower()}']) for n, j in JOINTS.items() for tag, D in (('oc', M), ('p2s', P))}
    out['per_walk'][w] = dict(p2s={s: {k: a[s][k] for k in K} for s in 'RL'}, oc={s: {k: b[s][k] for k in K} for s in 'RL'}, extra=extra)
for k in K:
    out['summary'][k] = {t: [out['per_walk'][w][t]['R'][k] - out['per_walk'][w][t]['L'][k] for w in W] for t in ('p2s', 'oc')}
for n in JOINTS:
    for t in ('oc', 'p2s'):
        R, L = ([out['per_walk'][w]['extra'][s][f'{n}_{t}'] for w in W] for s in 'RL')
        out['summary'][f'{n}_{t}'] = dict(diff=[r - l for r, l in zip(R, L)], R=R, L=L)
for k, v in out['summary'].items():
    print(k, {a: round(float(np.mean(b)), 1) for a, b in v.items()})
json.dump(out, open(ROOT / 'opencap/opencap_comparison.json', 'w'), indent=1)
