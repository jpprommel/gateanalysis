"""reports/index.html: what held up across all walks, graded. Contains numbers and grades only, no interpretation.
The person or agent reading it writes the interpretation separately, following agents/04-reporting.md."""
import base64
import html
import io
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from session import ROOT
from summarize import MIN_WALKS


def final_grade(m, oc):
    """Solid / Provisional / Depends on the body model / Not consistent / Too few walks. oc: right-minus-left per walk from the second body model, or None."""
    if len(m.get('R_minus_L', range(MIN_WALKS))) < MIN_WALKS:
        return 'Too few walks'
    if m['status'] == 'no':
        return 'Not consistent'
    if oc:
        o, a = np.asarray(oc, float), m['mean']
        same = (np.sign(o) == np.sign(a)).sum()
        if np.sign(o.mean()) != np.sign(a) or same < len(o) - 1 or abs(o.mean()) < 0.5 * abs(a):
            return 'Depends on the body model'
    return 'Solid' if m['status'] == 'solid' else 'Provisional'


def chart(S, keys):
    W = list(S['per_walk'])
    fig, ax = plt.subplots(1, len(keys), figsize=(3.6 * len(keys), 3.4), squeeze=False)
    for a, k in zip(ax[0], keys):
        m = S['measures'][k]
        for side, col in (('R', '#c2410c'), ('L', '#2563eb')):
            a.plot(range(len(W)), [m[side].get(w, np.nan) for w in W], 'o-', color=col, label={'R': 'right', 'L': 'left'}[side])
        a.set_title(m['label'].split('(')[0], fontsize=9, loc='left'); a.set_xticks(range(len(W)))
        a.set_xticklabels(W, rotation=60, ha='right', fontsize=7); a.spines[['top', 'right']].set_visible(False)
    ax[0][0].legend(frameon=False, fontsize=8); fig.tight_layout()
    b = io.BytesIO(); fig.savefig(b, format='png', dpi=140); plt.close(fig)
    return base64.b64encode(b.getvalue()).decode()


def main():
    S = json.loads((ROOT / 'summary.json').read_text())
    p = ROOT / 'opencap/opencap_comparison.json'
    OC = json.loads(p.read_text())['summary'] if p.exists() else {}
    e = html.escape
    rows, grades = [], {}
    for k, m in S['measures'].items():
        oc = OC.get(k, {}).get('oc')
        grades[k] = g = final_grade(m, oc)
        rows.append(f"<tr class='{g.split()[0]}'><td>{e(m['label'])}</td><td>{np.mean(list(m['R'].values())):.1f}</td><td>{np.mean(list(m['L'].values())):.1f}</td>"
                    f"<td>{m['mean']:+.1f}</td><td>{m['sign_agree']}</td><td>{'' if oc is None else f'{np.mean(oc):+.1f}'}</td>"
                    f"<td>{', '.join(f'{e(c)} {v:+.1f}' for c, v in m['by_condition'].items())}</td><td><b>{g}</b></td></tr>")
    keys = [k for k, g in grades.items() if g != 'Not consistent'] or list(S['measures'])[:3]
    walks = ''.join(f"<tr><td><a href='{e(w)}/report.html'>{e(w)}</a></td><td>{e(v['condition'])}</td><td>{v['strides']}</td><td>{v['cadence']:.0f}</td>"
                    f"<td>{v['step_len_cm']:.0f}</td><td>{v['step_width_cm']:.1f}</td><td>{'' if v['scale_ratio'] is None else format(v['scale_ratio'], '.2f')}</td>"
                    f"<td>{e(str(v['quality']))}</td></tr>" for w, v in S['per_walk'].items())
    (ROOT / 'reports/index.html').write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Walking session summary</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>body{{font:16px/1.55 system-ui,sans-serif;max-width:1040px;margin:0 auto;padding:32px 20px;color:#1f2a2e;background:#f6f4ee}}
table{{border-collapse:collapse;width:100%;font-size:14px;background:#fff;margin:12px 0}}td,th{{padding:7px 9px;border-bottom:1px solid #e6e1d4;text-align:left}}
.Solid b{{color:#0f766e}}.Depends b,.Provisional b{{color:#b45309}}.Not b,.Too b{{color:#6b7280}}img{{max-width:100%}}.w{{background:#fff8ec;border:1px solid #efc9a2;border-radius:10px;padding:12px 16px}}</style>
<h1>Walking session summary</h1><p class="w"><b>Measurements, not a diagnosis.</b> Video shows how joints move. It cannot show how strong, tight or active a muscle is.
Right-versus-left differences are far more reliable than any single angle. Clear exercise changes with a clinician.</p>
<h2>Right versus left, all walks</h2><table><tr><th>Measure</th><th>Right</th><th>Left</th><th>Right − left</th><th>Walks agreeing</th><th>2nd body model</th><th>By condition</th><th>Grade</th></tr>{''.join(rows)}</table>
<p><b>Solid</b>: same direction in all walks but at most one, above the minimum size, and in both cross-checks. <b>Provisional</b>: the same, but a cross-check was not run. <b>Depends on the body model</b>: solid in the main model, but
OpenCap's model reverses it, shrinks it by more than half, or shows it inconsistently. <b>Not consistent</b> and <b>Too few walks</b> (under 4): do not report as a finding.</p>
<img alt="Right and left values in each walk" src="data:image/png;base64,{chart(S, keys)}">
<h2>Walks</h2><table><tr><th>Walk</th><th>Condition</th><th>Strides per leg</th><th>Steps/min</th><th>Step length (cm)</th><th>Step width (cm)</th><th>Scale check</th><th>Tracking</th></tr>{walks}</table>
<p>Scale check: measured step length divided by belt speed × step time. It should be 0.97 to 1.03; outside that, no distance here can be trusted.</p></html>""")
    print('wrote', ROOT / 'reports/index.html', grades)


if __name__ == '__main__':
    main()
