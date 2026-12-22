"""Session folder and settings shared by every script here. Set GAIT_SESSION to the folder that holds session.toml."""
import os
import tomllib
from pathlib import Path

ROOT = Path(os.environ.get('GAIT_SESSION', '.')).resolve()


def load():
    p = ROOT / 'session.toml'
    if not p.exists():
        raise SystemExit(f'No session.toml in {ROOT}. Copy config/session.example.toml there, or set GAIT_SESSION.')
    return tomllib.loads(p.read_text())


def walks(cfg):
    return [n for n, s in cfg['segments'].items() if s.get('kind', 'walk') == 'walk']


def calibrations(cfg):
    return [n for n, s in cfg['segments'].items() if s.get('kind') == 'calibration']


if __name__ == '__main__':      # used by run_session.sh
    import sys
    c = load()
    what = sys.argv[1]
    print({'walks': lambda: ' '.join(walks(c)), 'height': lambda: c['subject']['height_m'], 'mass': lambda: c['subject']['mass_kg'],
           'side': lambda: c['subject'].get('focus_side', 'R'),
           'condition': lambda: c['segments'][sys.argv[2]]['condition']}[what]())
