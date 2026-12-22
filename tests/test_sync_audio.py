import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
SR = 16000


def room(seconds, seed=0):
    """footsteps on a noisy treadmill: uneven thumps over hum"""
    r = np.random.default_rng(seed); n = seconds * SR; x = 0.02 * r.normal(size=n) + 0.03 * np.sin(2 * np.pi * 60 * np.arange(n) / SR)
    t = 0.5
    while t < seconds - 0.5:
        i = int(t * SR); k = SR // 8
        x[i:i + k] += r.uniform(.3, .9) * r.normal(size=k) * np.exp(-np.arange(k) / (SR / 60)); t += r.normal(0.54, 0.04)
    return x


def save(p, x, seed):
    r = np.random.default_rng(seed)
    y = np.convolve(x, r.normal(size=20) * np.exp(-np.arange(20) / 4), 'same'); y = y / np.abs(y).max() * .7 + .01 * r.normal(size=len(y))
    wavfile.write(p, SR, (y * 32767).clip(-32767, 32767).astype(np.int16))


@pytest.mark.parametrize('side_from,rear_from', [(0.0, 7.303), (10.275, 0.0)])
def test_recovers_offset_in_both_directions(tmp_path, side_from, rear_from):
    x = room(90)
    save(tmp_path / 's.wav', x[int(side_from * SR):], 1); save(tmp_path / 'r.wav', x[int(rear_from * SR):], 2)
    r = subprocess.run([sys.executable, ROOT / 'walking/sync_audio.py', tmp_path / 's.wav', tmp_path / 'r.wav'], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    got = float(r.stdout.split('=')[1].split()[0])
    assert abs(got - (side_from - rear_from)) < 0.005, r.stdout


def test_refuses_unrelated_recordings(tmp_path):
    save(tmp_path / 's.wav', room(60, 1), 1); save(tmp_path / 'r.wav', room(60, 2), 2)
    r = subprocess.run([sys.executable, ROOT / 'walking/sync_audio.py', tmp_path / 's.wav', tmp_path / 'r.wav'], capture_output=True, text=True)
    assert r.returncode != 0, r.stdout
