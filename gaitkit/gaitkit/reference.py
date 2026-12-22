"""Reference ("typical") gait curves.

Default: APPROXIMATE textbook shapes for adult walking (shape after Perry & Burnfield and Winter),
drawn from a handful of points. They are good enough to show the shape of normal walking and to flag
large deviations, NOT a matched dataset. Replace them with speed-matched treadmill data:

  gaitkit analyze ... --reference my_reference.csv

CSV format (101 rows, phase 0..100 % of stride, degrees):
  phase,hip_mean,hip_sd,knee_mean,knee_sd,ankle_mean,ankle_sd
Optional first line starting with '#' is used as the source label shown in the report, e.g.
  # Fukuchi et al. 2018 PeerJ, treadmill, 1.2 m/s, CC BY 4.0
"""
from __future__ import annotations

import numpy as np

PH101 = np.linspace(0, 100, 101)

# phase % -> mean degrees (hip flexion +, knee flexion +, ankle dorsiflexion +), single SD
_TEXTBOOK = {
    'hip': ([0, 10, 30, 50, 60, 75, 87, 100], [30, 26, 8, -10, -6, 18, 33, 30], 5.0),
    'knee': ([0, 3, 14, 40, 50, 62, 72, 85, 100], [5, 8, 18, 5, 8, 38, 60, 35, 5], 5.0),
    'ankle': ([0, 7, 25, 45, 52, 62, 75, 88, 100], [0, -6, 5, 10, 6, -15, -2, 0, 0], 4.0),
}


class Reference:
    def __init__(self, name, mean, sd):
        self.name = name
        self.mean = {k: np.asarray(v, float) for k, v in mean.items()}
        self.sd = {k: np.asarray(v, float) for k, v in sd.items()}

    @classmethod
    def textbook(cls):
        mean = {k: np.interp(PH101, p, v) for k, (p, v, _) in _TEXTBOOK.items()}
        sd = {k: np.full(101, s) for k, (_, _, s) in _TEXTBOOK.items()}
        return cls('Approximate textbook reference (not speed-matched)', mean, sd)

    @classmethod
    def from_csv(cls, path):
        with open(path) as fh:
            first = fh.readline()
        name = first.lstrip('#').strip() if first.startswith('#') else f'Reference from {path}'
        data = np.genfromtxt(path, delimiter=',', names=True, comments='#')
        need = ['phase', 'hip_mean', 'hip_sd', 'knee_mean', 'knee_sd', 'ankle_mean', 'ankle_sd']
        miss = [c for c in need if c not in data.dtype.names]
        if miss:
            raise ValueError(f'{path}: missing columns {miss}')
        mean = {j: np.interp(PH101, data['phase'], data[j + '_mean']) for j in ('hip', 'knee', 'ankle')}
        sd = {j: np.interp(PH101, data['phase'], data[j + '_sd']) for j in ('hip', 'knee', 'ankle')}
        return cls(name, mean, sd)

    def at(self, joint, phase):
        phase = np.asarray(phase, float)
        out = np.interp(np.nan_to_num(phase), PH101, self.mean[joint])
        return np.where(np.isnan(phase), np.nan, out)

    def window_values(self):
        m = self.mean
        return dict(hip_ext=float(m['hip'][30:66].min()), hip_flex_swing=float(m['hip'][75:101].max()),
                    knee_load=float(m['knee'][0:31].max()), knee_swing=float(m['knee'][60:101].max()),
                    ankle_df=float(m['ankle'][10:56].max()), ankle_pf=float(m['ankle'][50:76].min()))
