"""Compute and cache the 10 Hz measurement series for every segment/camera."""
import sys, os, pickle, glob, json
from segments import SEGS, VIEW, MASK_CAMS, TOE_DIR
from series import rear_series, side_series
md, sd, out = sys.argv[1], sys.argv[2], sys.argv[3]; os.makedirs(out, exist_ok=True)
SIDE_OVERRIDE = {'A3_ipad': 'side'}
for name, (ses, t0, t1, kind) in SEGS.items():
    for cam in MASK_CAMS[ses]:
        key = f'{name}_{cam}'; f = f'{out}/{key}.pkl'
        if os.path.exists(f) or not glob.glob(f'{md}/{key}_*.npz'): continue
        view = SIDE_OVERRIDE.get(key, VIEW[(ses, cam)])
        try:
            r = rear_series(md, sd, key, kind) if view == 'rear' else side_series(md, sd, key, TOE_DIR[ses])
        except Exception as e:
            print('FAIL', key, repr(e), flush=True); continue
        r['view'] = view; pickle.dump(r, open(f, 'wb')); print('ok', key, view, len(r['frames']), flush=True)
