"""Which right-minus-left differences hold up across walks and methods. Writes summary.json in the session folder.

A difference is SOLID when all of these are true:
  - same sign in all walks but at most one, with at least MIN_WALKS walks
  - mean size at least 2 degrees (1.5 points for stance time, 2 cm for step length)
  - same sign with the planar side-view method and with the alternative camera calibration
If a cross-check was not run the result is PROVISIONAL, never SOLID: a missing check must not upgrade a result.
make_summary.py can still downgrade a SOLID result if a second body model disagrees."""
import json

import numpy as np

from session import ROOT, load, walks

LAB = dict(hip_ext='Hip extension at end of stance (deg; more negative = more extension)',
           hip_flex_swing='Hip flexion in swing (deg)', knee_load='Knee bend at landing (deg)',
           knee_swing='Knee bend in swing (deg)', ankle_df='Ankle bend over the foot, mid-stance (dorsiflexion, deg)',
           ankle_pf='Ankle push-off (plantarflexion, deg; more negative = more push-off)',
           mtp_ext='Big-toe bend at push-off (deg, NOT RELIABLE from 26-point pose)', fpa='Foot angle, toe-out + (deg)',
           stance='Time standing on the foot (% of stride)', step_len='Step length (cm)')
MIN = dict(stance=1.5, step_len=2.0)
MIN_WALKS = 4
NEVER_SOLID = {'mtp_ext'}


def grade(diff, others, minimum):
    """diff: right-minus-left per walk. others: mean difference from each cross-check, None where not run."""
    diff = np.asarray(diff, float)
    sign = np.sign(diff.mean())
    agree = int((np.sign(diff) == sign).sum())
    others = list(others)
    passes = (len(diff) >= MIN_WALKS and agree >= len(diff) - 1 and abs(diff.mean()) >= minimum
              and all(o is None or np.sign(o) == sign for o in others))
    return agree, ('no' if not passes else 'provisional' if None in others else 'solid')


def main():
    cfg = load()
    W = walks(cfg)
    cond = {w: cfg['segments'][w]['condition'] for w in W}
    R = {(w, v): json.loads(p.read_text()) for w in W for v in ('', '__planar', '__altcal')
         if (p := ROOT / f'reports/{w}{v}/results.json').exists()}

    def val(w, v, k):
        r = R.get((w, v))
        if r is None:
            return None
        m = r['metrics']
        if k == 'step_len':
            return m['step_len']['R'] * 100, m['step_len']['L'] * 100
        a, b = m['R'].get(k), m['L'].get(k)
        return None if a is None or b is None or not np.isfinite([a, b]).all() else (a, b)

    out = dict(walks=W, conditions=cond, measures={}, per_walk={})
    v = cfg.get('treadmill', {}).get('speed_mps')
    for w in W:
        if (w, '') not in R:
            print(f'{w}: no report, skipped'); continue
        r = R[w, '']; m = r['metrics']
        mean_step = (m['step_len']['R'] + m['step_len']['L']) / 2
        # at a fixed belt speed, step length must equal belt speed x step time: a check of the 3D scale that does not use height
        ratio = mean_step / (v * 60 / m['cadence']) if v and m.get('cadence') else None
        out['per_walk'][w] = dict(condition=cond[w], step_width_cm=m['step_width'] * 100, step_len_cm=mean_step * 100, cadence=m.get('cadence'),
                                  strides=m['R']['n_strides'], angle_source=r['angle_source'], quality=r['quality']['level'], scale_ratio=ratio)
        if ratio and abs(ratio - 1) > 0.03:
            print(f'WARNING {w}: step length is {ratio:.2f}x what the belt speed predicts. Fix the scale before reading any distance.')
    for k, lab in LAB.items():
        rec = {v_: {w: x for w in W if (x := val(w, v_, k))} for v_ in ('', '__planar', '__altcal')}
        if not rec['']:
            continue
        diff = {w: a - b for w, (a, b) in rec[''].items()}
        other = {v_: (float(np.mean([a - b for a, b in rec[v_].values()])) if rec[v_] else None) for v_ in ('__planar', '__altcal')}
        agree, status = grade(list(diff.values()), other.values(), MIN.get(k, 2.0))
        status = 'no' if k in NEVER_SOLID else status
        by = {c: float(np.mean([d for w, d in diff.items() if cond[w] == c])) for c in dict.fromkeys(cond[w] for w in diff)}
        d = np.array(list(diff.values()))
        out['measures'][k] = dict(label=lab, R={w: a for w, (a, b) in rec[''].items()}, L={w: b for w, (a, b) in rec[''].items()},
                                  R_minus_L=diff, mean=float(d.mean()), sd=float(d.std()), sign_agree=f'{agree}/{len(d)}',
                                  planar_mean=other['__planar'], altcal_mean=other['__altcal'], by_condition=by, status=status)
        f = lambda x: 'not run' if x is None else f'{x:+.1f}'
        print(f"{lab[:58]:58s} mean {d.mean():+6.1f}  agree {agree}/{len(d)}  planar {f(other['__planar'])}  altcal {f(other['__altcal'])}  {'' if status == 'no' else status.upper()}")
    (ROOT / 'summary.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
