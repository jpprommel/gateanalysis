#!/usr/bin/env python3
"""Refuse files that look personal. Checks everything git tracks or has staged. See PRIVACY.md.

Exit code 1 if anything is found. Optional .private-terms (gitignored): one word or phrase per line that must never appear."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLOCKED = {'.mov', '.mp4', '.m4v', '.heic', '.jpg', '.jpeg', '.trc', '.mot', '.osim', '.sto', '.npz', '.npy', '.pkl', '.wav', '.pcm', '.csv', '.onnx', '.zip'}
NAMES = {'session.toml', 'results.json', 'toe_results.json', 'summary.json', 'unified.json', '.env', '.private-terms'}
MAX = 2_000_000
PATTERNS = [('home-folder path', re.compile(r'(?:/Users/|/home/|C:\\Users\\)(?!you\b|me\b|<)[A-Za-z0-9._-]+')),
            ('email address', re.compile(r'\b[\w.+-]+@(?!example\.)[\w-]+\.(?:com|org|edu|net|io)\b')),
            ('private key', re.compile(r'BEGIN [A-Z ]*PRIVATE KEY'))]
SELF = {'tools/check_privacy.py'}
VENDOR = '/vendor/'


def scan(files, terms=()):
    bad = []
    for rel in files:
        p = ROOT / rel
        if not p.is_file():
            continue
        if p.suffix.lower() in BLOCKED or p.name in NAMES:
            bad.append((rel, 'blocked file type or name')); continue
        if p.stat().st_size > MAX:
            bad.append((rel, f'larger than {MAX // 1_000_000} MB')); continue
        data = p.read_bytes()
        if b'\0' in data[:4096] or rel in SELF or VENDOR in rel:
            continue
        for i, line in enumerate(data.decode('utf-8', 'replace').splitlines(), 1):
            bad += [(f'{rel}:{i}', what) for what, rx in PATTERNS if rx.search(line)]
            bad += [(f'{rel}:{i}', 'term from .private-terms') for t in terms if re.search(rf'\b{re.escape(t)}\b', line, re.I)]
    return bad


def main():
    out = subprocess.run(['git', 'ls-files', '--cached', '-z'], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    files = [f for f in out.split('\0') if f]
    t = ROOT / '.private-terms'
    terms = [x.strip() for x in t.read_text().splitlines() if x.strip()] if t.exists() else []
    bad = scan(files, terms)
    for where, what in bad:
        print(f'{where}: {what}')
    print(f'{len(files)} files checked, {len(bad)} problem(s)' + ('' if terms else '. No .private-terms file, so names and medical terms were not checked.'))
    return 1 if bad or not files else 0


if __name__ == '__main__':
    sys.exit(main())
