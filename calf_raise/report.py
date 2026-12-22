"""report/index.html from results.json (and toe_results.json if present). Numbers and grades only, no interpretation:
write that separately, following agents/04-reporting.md.  usage: report.py <results_dir> <out_dir>"""
import base64
import html
import io
import json
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from segments import NO_TILT

COL = {'R': '#c2410c', 'L': '#2563eb'}
NAME = {'R': 'right', 'L': 'left'}
NORM = (9.3, 9.6)   # median peak heel height, 500 healthy adults (Sleeswijk Visser et al. 2025). Compare with care, see docs/05


def png(fig):
    b = io.BytesIO(); fig.savefig(b, format='png', dpi=130, bbox_inches='tight'); plt.close(fig)
    return 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode()


def compare(S, key, skip=()):
    """Right vs left over single-leg sets that have this measurement. Consistent = the two sides do not overlap at all."""
    v = {leg: {n: s['summary'][key]['mean'] for n, s in S.items() if s['kind'] == 'single' and s['stance'] == leg and key in s['summary'] and n not in skip}
         for leg in 'RL'}
    r, l = list(v['R'].values()), list(v['L'].values())
    if not r or not l:
        return None
    apart = min(r) > max(l) or max(r) < min(l)
    enough = len(r) >= 2 and len(l) >= 2
    return dict(R=float(np.mean(r)), L=float(np.mean(l)), sets=v, grade='Consistent' if apart and enough else 'Overlaps' if enough else 'Too few sets')


MEASURES = [('height_cm', 'Peak heel height, side camera (cm)', ()), ('pitch', 'Foot angle to the floor at the top (deg, needs no ruler)', ()),
            ('heel_bottom', 'Heel tilt standing flat (deg, + = in)', NO_TILT), ('heel_top', 'Heel tilt at the top (deg, + = in)', NO_TILT),
            ('wobble_mm', 'Side-to-side ankle wobble (mm)', ()), ('dur', 'Seconds per rep', ())]


def main(rd, out):
    S = json.load(open(f'{rd}/results.json'))['segments']
    os.makedirs(out, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 3.8))
    names = sorted((n for n, s in S.items() if s['kind'] == 'single'), key=lambda n: (S[n]['session'], S[n]['stance'], n))
    rng = np.random.default_rng(0)
    for x, n in enumerate(names):
        h = [r.get('height_cm', r.get('height_est_cm')) for r in S[n]['reps'] if not r['outlier']]
        c = COL[S[n]['stance']]
        ax.scatter(x + rng.uniform(-.12, .12, len(h)), h, s=10, color=c, alpha=.5, lw=0); ax.plot([x - .3, x + .3], [np.median(h)] * 2, color=c, lw=3)
    ax.axhspan(*NORM, color='#9aa0a3', alpha=.3, lw=0)
    ax.set_xticks(range(len(names))); ax.set_xticklabels([n + ('' if S[n]['has_side'] else '*') for n in names]); ax.set_ylim(0, None)
    ax.set_ylabel('peak heel height (cm)'); ax.set_title('Every counted rep. Orange right, blue left. Grey: published adult median. * = estimated from the rear camera', fontsize=9, loc='left')
    ax.spines[['top', 'right']].set_visible(False)
    c1 = png(fig)
    rows = ''
    for k, lab, skip in MEASURES:
        m = compare(S, k, skip)
        if m:
            f = lambda leg: ', '.join(f'{n} {v:.1f}' for n, v in m['sets'][leg].items())
            rows += f"<tr><td>{lab}</td><td>{m['R']:.1f}</td><td>{m['L']:.1f}</td><td>{m['grade']}</td><td class=s>{f('R')}<br>{f('L')}</td></tr>"
    toe = ''
    if os.path.exists(f'{rd}/toe_results.json'):
        T = json.load(open(f'{rd}/toe_results.json'))
        fig, ax = plt.subplots(figsize=(7, 3.6))
        for n, t in T.items():
            hs = sorted(int(k) for k in t['bend_by_heel_cm']); ax.plot(hs, [t['bend_by_heel_cm'][str(k)] for k in hs], 'o-', color=COL[t['foot']], label=f"{n} ({NAME[t['foot']]})")
        ax.set_xlabel('heel height (cm)'); ax.set_ylabel('big-toe bend from flat (deg)'); ax.legend(frameon=False, fontsize=8); ax.spines[['top', 'right']].set_visible(False)
        toe = ('<h2>Big toe</h2><p>Compare the two feet <b>at the same heel height</b>. A foot that rises less also bends its toe less, and that alone is not stiffness. '
               'A calf raise uses only about the first 30 degrees of the joint, so it cannot show stiffness beyond that.</p>'
               f'<img alt="Big-toe bend against heel height for each set" src="{png(fig)}">')
    link = lambda n: f"<a href='videos/{n}_overlay.mp4'>{n}</a>" if os.path.exists(f'{out}/videos/{n}_overlay.mp4') else n
    sets = ''.join(f"<tr><td>{link(n)}</td><td>{'both' if s['kind'] == 'two' else NAME[s['stance']]}</td><td>{s['n_reps']}</td><td>{s['n_outliers']}</td><td>{html.escape(s['rep_source'])}</td></tr>" for n, s in S.items())
    open(f'{out}/index.html', 'w').write(f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Calf raise session</title><meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{{font:16px/1.55 system-ui,sans-serif;max-width:1000px;margin:0 auto;padding:32px 20px;background:#f6f4ee;color:#1f2a2e}}table{{border-collapse:collapse;width:100%;background:#fff;font-size:14px}}
td,th{{padding:7px 9px;border-bottom:1px solid #e6e1d4;text-align:left}}.s{{font-size:12px;color:#5b6468}}img{{max-width:100%}}.w{{background:#fff8ec;border:1px solid #efc9a2;border-radius:10px;padding:12px 16px}}</style>
<h1>Calf raise session</h1><p class="w"><b>Measurements, not a diagnosis.</b> 2D from each camera, not a 3D model. Centimetres depend on the foot length entered in segments.py; right versus left does not.
Heel tilt depends on the rear camera being square to the heel.</p><img alt="Peak heel height for every rep" src="{c1}">
<h2>Right versus left, single-leg sets</h2><table><tr><th>Measure</th><th>Right</th><th>Left</th><th>Across sets</th><th>Each set (right, then left)</th></tr>{rows}</table>
<p><b>Consistent</b>: every right set is above, or every one below, every left set. <b>Overlaps</b>: do not report as a difference.</p>{toe}
<h2>Sets</h2><table><tr><th>Set</th><th>Foot</th><th>Reps counted</th><th>Excluded</th><th>Heel height from</th></tr>{sets}</table></html>""")
    print('wrote', f'{out}/index.html')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
