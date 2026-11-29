"""Commit and push new OCR results (data/ocr/*.json) every few minutes.

usage: python tools/autosave.py [interval_minutes=10] [stop_at_count=244]
Stops by itself once data/ocr holds stop_at_count JSON files (after a final push).
"""
import subprocess, sys, time, pathlib, datetime

REPO = pathlib.Path(__file__).resolve().parent.parent
OCR = REPO / 'data' / 'ocr'
interval = float(sys.argv[1]) if len(sys.argv) > 1 else 10
target = int(sys.argv[2]) if len(sys.argv) > 2 else 244


def git(*args):
    return subprocess.run(['git', *args], cwd=REPO, capture_output=True, text=True, encoding='utf-8')


def save():
    git('add', 'data/ocr')
    if git('diff', '--cached', '--quiet').returncode == 0:
        return False
    n = len(list(OCR.glob('*.json')))
    msg = f'OCR progress: {n} transcripts\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n'
    git('commit', '-q', '-m', msg)
    r = git('push', '-q')
    stamp = datetime.datetime.now().strftime('%H:%M')
    print(stamp, 'saved', n, 'push ok' if r.returncode == 0 else 'push FAILED: ' + r.stderr.strip(), flush=True)
    return True


while True:
    save()
    if len(list(OCR.glob('*.json'))) >= target:
        print('target reached, exiting', flush=True)
        break
    time.sleep(interval * 60)
