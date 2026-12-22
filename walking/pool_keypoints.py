"""Pool all walks for the one shared camera geometry, then freeze it.

  pool_keypoints.py pool   -> pooled_side.npz, pooled_rear.npz (every third frame of every walk)
  pool_keypoints.py freeze pooled_calib.json extrinsics.json   (keeps R, t and the leg length recon3d.py uses for scale)

Only valid when neither camera moved between the walks."""
import json
import sys

import numpy as np

from session import ROOT, load, walks

if sys.argv[1] == 'pool':
    K = {c: [[], []] for c in ('side', 'rear')}
    for w in walks(load()):
        d = {c: np.load(ROOT / f'pose/{w}_{c}.npz') for c in K}
        n = min(len(d[c]['kp']) for c in K)          # the two cameras must stay frame-matched after pooling
        for c in K:
            K[c][0].append(d[c]['kp'][:n:3]); K[c][1].append(d[c]['sc'][:n:3])
    for c, (kp, sc) in K.items():
        np.savez_compressed(ROOT / f'pooled_{c}.npz', kp=np.concatenate(kp), sc=np.concatenate(sc))
        print(c, sum(map(len, kp)), 'frames')
else:
    c = json.load(open(sys.argv[2]))
    json.dump(dict(R=c['R'], t=c['t'], scale_leg=c['leg_len_model']), open(sys.argv[3], 'w'))
    print('wrote', sys.argv[3], f"(cameras {c['cam_angle_deg']:.0f} deg apart, median error {c['median_err_px']:.1f} px)")
