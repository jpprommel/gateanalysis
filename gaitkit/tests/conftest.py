"""Shared fixtures: synthetic Pose2Sim sessions built with tools/make_synthetic.py (no pose model needed)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MAKE = ROOT / 'tools' / 'make_synthetic.py'
PLANTED = {'ankle_pf', 'hip_ext', 'fpa', 'step_width'}   # faults make_synthetic plants on the faulted side


def make_session(path, *flags):
    subprocess.run([sys.executable, str(MAKE), str(path), *flags], check=True, capture_output=True, text=True)
    return Path(path)


def analyze(session, *flags):
    """Run `gaitkit analyze` in-process; return (exit code, results dict or None, stderr text)."""
    r = subprocess.run([sys.executable, '-m', 'gaitkit', 'analyze', str(session), *flags],
                       capture_output=True, text=True, cwd=ROOT)
    res = None
    p = Path(session) / 'report' / 'results.json'
    if r.returncode == 0 and p.exists():
        res = json.loads(p.read_text())
    return r.returncode, res, r.stdout + r.stderr


def keys(res):
    return [i['key'] for i in res['recommendations']['items']]


@pytest.fixture(scope='session')
def sess_dir(tmp_path_factory):
    return tmp_path_factory.mktemp('sessions')


@pytest.fixture(scope='session')
def faulted_R(sess_dir):
    s = make_session(sess_dir / 'faultR', '--faults', 'R', '--duration', '20', '--no-video')
    code, res, log = analyze(s, '--no-video')
    assert code == 0, log
    return res


@pytest.fixture(scope='session')
def video_session(sess_dir):
    """Right-faulted session with videos, bystanders and empty frames in the raw JSON, rendered overlays."""
    s = make_session(sess_dir / 'video', '--faults', 'R', '--duration', '12', '--people', '3', '--empty-every', '25')
    code, res, log = analyze(s, '--max-frames', '240')
    assert code == 0, log
    return s, res, log
