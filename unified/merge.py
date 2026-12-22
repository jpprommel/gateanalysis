"""Join a walking session and a calf-raise session into unified.json and unified.md, so both can be read as one picture.

  merge.py --walk <walking session folder> --calf <folder with results.json> --out <folder>

Every number is copied from the two sessions' own result files. Nothing is typed in by hand, so the text cannot drift from the data."""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE / 'walking'), str(HERE / 'calf_raise')]


def merge(walk, calf):
    from make_summary import final_grade
    from report import MEASURES, compare
    S = json.loads((walk / 'summary.json').read_text())
    p = walk / 'opencap/opencap_comparison.json'
    OC = json.loads(p.read_text())['summary'] if p.exists() else {}
    mean = lambda d: sum(d.values()) / len(d)
    rows = [dict(source='walking', key=k, label=m['label'], R=mean(m['R']), L=mean(m['L']), agree=m['sign_agree'],
                 grade=final_grade(m, OC.get(k, {}).get('oc'))) for k, m in S['measures'].items()]
    C = json.loads((calf / 'results.json').read_text())['segments']
    for k, lab, skip in MEASURES:
        if m := compare(C, k, skip):
            rows.append(dict(source='calf raise', key=k, label=lab, R=m['R'], L=m['L'], agree=f"{len(m['sets']['R'])} right, {len(m['sets']['L'])} left sets", grade=m['grade']))
    toe = {}
    if (calf / 'toe_results.json').exists():
        for n, t in json.loads((calf / 'toe_results.json').read_text()).items():
            toe[n] = dict(foot=t['foot'], bend_by_heel_cm=t['bend_by_heel_cm'], deg_per_cm=t['deg_per_cm'])
    both = {n: {s: v['summary'][f'{s}_height_est_cm']['mean'] for s in 'RL'} for n, v in C.items() if v['kind'] == 'two' and 'R_height_est_cm' in v['summary']}
    return dict(rows=rows, both_feet_heel_cm=both, toe=toe, strides_per_leg=sum(w['strides'] for w in S['per_walk'].values()),
                reps=sum(v['n_reps'] for v in C.values()))


def markdown(D):
    t = ['# Combined session', '', f"{D['strides_per_leg']} walking strides per leg, {D['reps']} calf-raise reps. Measurements, not a diagnosis.", '',
         '| Task | Measure | Right | Left | Right − left | Agreement | Grade |', '|---|---|---|---|---|---|---|']
    t += [f"| {r['source']} | {r['label']} | {r['R']:.1f} | {r['L']:.1f} | {r['R'] - r['L']:+.1f} | {r['agree']} | {r['grade']} |" for r in D['rows']]
    h = next((r for r in D['rows'] if r['key'] == 'height_cm'), None)
    if h and D['both_feet_heel_cm']:
        b = D['both_feet_heel_cm'].values()
        t += ['', '## Load test', '', f"Right heel height as a share of left: {100 * h['R'] / h['L']:.0f}% on one leg, {100 * sum(x['R'] for x in b) / sum(x['L'] for x in b):.0f}% on two.",
              'A gap that appears only on one leg points toward strength or endurance. A gap in both points toward range. Neither is proof.']
    return '\n'.join(t) + '\n'


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ('walk', 'calf', 'out'):
        ap.add_argument('--' + a, type=Path, required=True)
    a = ap.parse_args()
    D = merge(a.walk, a.calf)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / 'unified.json').write_text(json.dumps(D, indent=1)); (a.out / 'unified.md').write_text(markdown(D))
    print(markdown(D))
