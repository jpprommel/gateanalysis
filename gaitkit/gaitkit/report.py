"""Self-contained HTML report (plus sibling H.264 videos) and portable results files."""
from __future__ import annotations

import base64
import datetime as dt
import html
import io
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from gaitkit.analysis import CONFIDENCE
from gaitkit.reference import PH101

RED, BLUE, BAND = '#c0392b', '#2563eb', '#9bd0c9'


# ------------------------------------------------------------------ results files
def save_results(out, recs, path_dir, op):
    d = Path(path_dir)
    arrays = {'frames': np.asarray(out['frames']), 'times': np.asarray(out['times'])}
    for s in 'RL':
        r = out['res'][s]
        for k, v in r.items():
            if k == 'cyc':
                for j, c in v.items():
                    arrays[f'{s}_cyc_{j}'] = c
            elif isinstance(v, np.ndarray):
                arrays[f'{s}_{k}'] = v
        arrays[f'{s}_bounds'] = np.asarray(r['bounds'])
    np.savez_compressed(d / 'curves.npz', **arrays)
    meta = {k: v for k, v in out.items() if k not in ('res', 'frames', 'times')}
    meta['operated_side'] = op
    meta['recommendations'] = recs
    (d / 'results.json').write_text(json.dumps(meta, indent=2, default=_jsonable))


def _jsonable(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


# ------------------------------------------------------------------ figures
def _png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=110, bbox_inches='tight')
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def fig_curves(out, op, reference):
    oth = 'L' if op == 'R' else 'R'
    res = out['res']
    fig, ax = plt.subplots(1, 3, figsize=(14, 3.9))
    labels = {'hip': 'Hip flexion (+) / extension (-)', 'knee': 'Knee flexion', 'ankle': 'Ankle dorsiflexion (+) / plantarflexion (-)'}
    for a, j in zip(ax, ('hip', 'knee', 'ankle')):
        mu, sd = reference.mean[j], reference.sd[j]
        a.fill_between(PH101, mu - 2 * sd, mu + 2 * sd, color=BAND, alpha=.55, lw=0, label='approx. reference band')
        for s, col in ((oth, BLUE), (op, RED)):
            c = res[s]['cyc'][j]
            a.plot(PH101, c.mean(0), color=col, lw=2.2, label=f'{"operated" if s == op else "other"} ({s})')
            a.fill_between(PH101, c.mean(0) - c.std(0), c.mean(0) + c.std(0), color=col, alpha=.13, lw=0)
        a.axvline(60, color='#999', lw=.8, ls=':')
        a.set_title(labels[j], fontsize=10)
        a.set_xlabel('% of stride (heel strike to heel strike; dotted line ~ toe-off)', fontsize=8)
        a.set_ylabel('degrees')
        a.grid(alpha=.3)
    ax[0].legend(fontsize=7, loc='upper center')
    fig.tight_layout()
    return _png(fig)


def fig_fpa(out, op):
    oth = 'L' if op == 'R' else 'R'
    fig, a = plt.subplots(figsize=(6.5, 3.0))
    a.axhspan(5, 15, color=BAND, alpha=.4, lw=0, label='typical range (approx.)')
    for s, col in ((oth, BLUE), (op, RED)):
        a.plot(out['res'][s]['fpa'], marker='o', ms=3, color=col, label=f'{s} foot')
    a.set_title('Foot angle per stride (toe-out +)', fontsize=10)
    a.set_xlabel('stride #'); a.set_ylabel('degrees'); a.grid(alpha=.3); a.legend(fontsize=7)
    fig.tight_layout()
    return _png(fig)


# ------------------------------------------------------------------ html
CSS = """
body{margin:0;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;color:#1f2a2e;background:#f6f4ee}
main{max-width:1180px;margin:0 auto;padding:32px 24px 64px}
h1{font-size:34px;margin:0 0 6px} h2{font-size:22px;margin:36px 0 12px} h3{font-size:17px;margin:0 0 6px}
.sub{color:#5b6468} .card{background:#fff;border:1px solid #ddd8c9;border-radius:12px;padding:18px;margin:12px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:14px}
.tag{display:inline-block;font-size:12px;font-weight:700;padding:2px 9px;border-radius:999px;margin-right:6px}
.higher{background:#d9efec;color:#0b5a53}.medium{background:#fbe6cf;color:#8a4a07}.low{background:#f1d5d5;color:#8a1f1f}
.good{background:#d9efec;color:#0b5a53}.fair{background:#fbe6cf;color:#8a4a07}.poor{background:#f1d5d5;color:#8a1f1f}
table{border-collapse:collapse;width:100%;background:#fff;font-size:14px} td,th{border-bottom:1px solid #eee;padding:7px 9px;text-align:left}
th{background:#f0ede4} .num{text-align:right;font-variant-numeric:tabular-nums}
ul{margin:6px 0 0 18px;padding:0} li{margin:3px 0} video{width:100%;border-radius:10px;background:#000}
.warn{background:#fff8ec;border-color:#efc9a2} img{max-width:100%} details pre{white-space:pre-wrap;font-size:12px}
button{font:inherit;padding:6px 14px;border-radius:8px;border:1px solid #bbb;background:#fff;cursor:pointer;margin-right:6px}
button.on{background:#0f766e;color:#fff;border-color:#0f766e}
"""

METRIC_ROWS = [
    ('Hip extension at end of stance (deg, more negative = further behind)', 'hip_ext', 'joint'),
    ('Hip flexion in swing (deg)', 'hip_flex_swing', 'joint'),
    ('Knee bend just after landing (deg)', 'knee_load', 'joint'),
    ('Knee bend in swing (deg)', 'knee_swing', 'joint'),
    ('Ankle bend in mid-stance, dorsiflexion (deg)', 'ankle_df', 'joint'),
    ('Ankle point-down at push-off, plantarflexion (deg)', 'ankle_pf', 'joint'),
]


def _e(x):
    return html.escape(str(x))


def write_report(out, recs, op, reference, report_dir, videos=None, meta=None, log_lines=None, embed=None):
    """videos: dict label -> filename (relative to report_dir) or embedded data URI."""
    report_dir = Path(report_dir)
    meta = meta or {}
    m, q = out['metrics'], out['quality']
    oth = 'L' if op == 'R' else 'R'
    A, B, N = m[op], m[oth], m['norm']
    date = meta.get('date') or dt.date.today().isoformat()
    parts = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
             f'<title>Gait report {date}</title><style>{CSS}</style></head><body><main>']
    parts.append(f'<div class="sub">gaitkit report</div><h1>Walking analysis, {date}</h1>')
    info = [f'Operated side: <b>{op}</b>', f'Speed: <b>{_e(meta.get("speed") or "not recorded")}</b>',
            f'Footwear: <b>{_e(meta.get("footwear") or "not recorded")}</b>',
            f'Strides: <b>{A["n_strides"]} {op} / {B["n_strides"]} {oth}</b>', f'Cadence: <b>{m["cadence"]:.0f} steps/min</b>']
    parts.append('<p class="sub">' + ' &middot; '.join(info) + '</p>')
    parts.append(f'<p><span class="tag {q["level"]}">Data quality: {q["level"]}</span>'
                 + (_e('; '.join(q['issues'])) if q['issues'] else 'no issues detected') + f' &middot; Angles: {_e(out["angle_source"])}</p>')
    parts.append(f'<div class="card warn"><b>Read this first.</b> {_e(recs["safety"])}</div>')

    # focus cards
    parts.append('<h2>Focus areas, ranked</h2>')
    items = recs['items']
    if not items:
        parts.append('<div class="card">No measure crossed the flag thresholds in this session.</div>')
    parts.append('<div class="grid">')
    for k, it in enumerate(items[:3], 1):
        conf = it['confidence'].split('-')[0]
        parts.append(f'<div class="card"><h3>{k}. {_e(it["title"])}</h3><span class="tag {conf}">confidence: {_e(it["confidence"])}</span>'
                     f'<p><b>What we measured.</b> {_e(it["evidence"])}<br><span class="sub">Flag rule: {_e(it["threshold"])}</span></p>'
                     f'<p><b>Possible reasons.</b> {_e(it["why"])}</p>'
                     '<p><b>Muscles and areas to focus on</b></p><ul>' + ''.join(f'<li>{_e(x)}</li>' for x in it['focus']) + '</ul>'
                     '<p><b>How to train them</b> (once cleared)</p><ul>' + ''.join(f'<li>{_e(x)}</li>' for x in it['train']) + '</ul>'
                     '<p><b>Walking cues</b></p><ul>' + ''.join(f'<li>{_e(x)}</li>' for x in it['cues']) + '</ul></div>')
    parts.append('</div>')
    if items[3:]:
        parts.append('<div class="card"><b>Other findings</b><ul>' + ''.join(
            f'<li>{_e(it["title"])}: {_e(it["evidence"])} <span class="tag {it["confidence"].split("-")[0]}">{_e(it["confidence"])}</span>'
            f'<br><span class="sub">Focus: {_e("; ".join(it["focus"]))}. Try: {_e("; ".join(it["train"]))}. Cue: {_e(" ".join(it["cues"]))}</span></li>'
            for it in items[3:]) + '</ul></div>')
    if recs['typical']:
        parts.append('<div class="card"><b>Looks typical</b><ul>' + ''.join(f'<li>{_e(t)}</li>' for t in recs['typical']) + '</ul></div>')

    # videos
    if videos:
        parts.append('<h2>Your walking, with the tracked skeleton</h2>')
        parts.append('<p class="sub">Dots and lines are the tracked joints. On the operated leg, a segment turns <b style="color:#e02828">red</b> '
                     'when it is more than a few degrees off your other leg at the same point in the stride. The panel on the right draws '
                     'your operated leg (dark) over two ghosts: the approximate textbook reference (green) and your other leg mirrored (blue), '
                     'which is the fairest "what normal looks like for you".</p>')
        keys = list(videos)
        parts.append('<div>' + ''.join(f'<button data-v="{i}" class="{"on" if i == 0 else ""}">{_e(k)}</button>' for i, k in enumerate(keys)) + '</div>')
        for i, k in enumerate(keys):
            parts.append(f'<video data-v="{i}" src="{_e(videos[k])}" controls loop muted playsinline style="margin-top:10px;{"" if i == 0 else "display:none"}"></video>')
        parts.append('<p class="sub">Tip: slow it down with the player speed menu, or step frame by frame when paused.</p>')
        parts.append("""<script>document.querySelectorAll('button[data-v]').forEach(b=>b.onclick=()=>{
document.querySelectorAll('button[data-v]').forEach(x=>x.classList.toggle('on',x===b));
document.querySelectorAll('video[data-v]').forEach(v=>{const on=v.dataset.v===b.dataset.v;v.style.display=on?'':'none';if(!on)v.pause();});});</script>""")

    # curves
    parts.append('<h2>Joint angles across one stride</h2>')
    parts.append(f'<p class="sub">Mean of all counted strides; shaded = stride-to-stride spread. Band: {_e(reference.name)}.</p>')
    parts.append(f'<img alt="joint curves" src="data:image/png;base64,{fig_curves(out, op, reference)}">')
    parts.append(f'<img alt="foot angle" src="data:image/png;base64,{fig_fpa(out, op)}">')

    # metrics table
    parts.append('<h2>Numbers</h2><table><tr><th>Measure</th><th class="num">Operated</th><th class="num">Other</th>'
                 '<th class="num">Reference (approx.)</th><th>Confidence</th></tr>')
    def row(lab, a, b, n, conf):
        parts.append(f'<tr><td>{_e(lab)}</td><td class="num">{a}</td><td class="num">{b}</td><td class="num">{n}</td>'
                     f'<td><span class="tag {conf}">{conf}</span></td></tr>')
    for lab, k, _ in METRIC_ROWS:
        row(lab, f'{A[k]:.1f}', f'{B[k]:.1f}', f'{N[k]:.1f}', CONFIDENCE[k])
    row('Foot angle, toe-out + (deg)', f'{A["fpa"]:.1f} &plusmn; {A["fpa_sd"]:.1f}', f'{B["fpa"]:.1f} &plusmn; {B["fpa_sd"]:.1f}', '5 to 15', CONFIDENCE['fpa'])
    row('Step length (cm)', f'{m["step_len"][op] * 100:.0f}', f'{m["step_len"][oth] * 100:.0f}', '', CONFIDENCE['step_len'])
    row('Step width, heel to heel (cm)', f'{m["step_width"] * 100:.0f}', '(both feet)', '5 to 12', CONFIDENCE['step_width'])
    row('Share of stride on the foot (%)', f'{A["stance"]:.0f}', f'{B["stance"]:.0f}', 'about 60', CONFIDENCE['stance'])
    row('Stride time (s)', f'{A["stride_t"]:.2f}', f'{B["stride_t"]:.2f}', '', CONFIDENCE['stride_t'])
    row('Pelvis dip in own stance (cm, negative = other hip drops)', f'{A["pelvic_drop"] * 100:.1f}', f'{B["pelvic_drop"] * 100:.1f}', 'about 0', CONFIDENCE['pelvic_drop'])
    if 'mtp_ext' in A:
        row('Big-toe joint bend at push-off (deg, experimental: model estimate, no toe joint is tracked)', f'{A["mtp_ext"]:.0f}', f'{B["mtp_ext"]:.0f}', '', 'low')
    parts.append('</table>')

    parts.append(f'<h2>Limits</h2><div class="card warn">{_e(recs["limits"])} Reference curves: {_e(reference.name)}. '
                 'Compare treadmill to treadmill only, at the same speed and footwear.</div>')
    log = list(out.get('notes', [])) + list(log_lines or [])
    parts.append('<details class="card"><summary>Run log and notes</summary><pre>' + _e('\n'.join(log) or 'no notes') + '</pre></details>')
    parts.append(f'<p class="sub">Generated {dt.datetime.now().isoformat(timespec="minutes")} by gaitkit. Stays on your computer; nothing is uploaded.</p>')
    parts.append('</main></body></html>')
    path = report_dir / 'report.html'
    path.write_text('\n'.join(parts), encoding='utf-8')
    return path


def data_uri(mp4_path):
    return 'data:video/mp4;base64,' + base64.b64encode(Path(mp4_path).read_bytes()).decode()
