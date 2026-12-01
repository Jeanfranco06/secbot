"""Download the exact public training source and verify its content hash."""
from pathlib import Path
import hashlib
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
REVISION = '536179437b7d5ffc709cd003e3d063f07223affe'
SHA256 = '18ef4fff1acb8986f0ab01e83ede6025420c829656af5a377560fce17e153b97'
URL = f'https://huggingface.co/datasets/sahith002/phishing-email-dataset/resolve/{REVISION}/Phishing_Email.csv'

if __name__ == '__main__':
    target = ROOT / 'docs/research/benchmark/public_email/Phishing_Email.csv'
    target.parent.mkdir(parents=True, exist_ok=True)
    data = target.read_bytes() if target.exists() else urllib.request.urlopen(URL, timeout=120).read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit('Dataset SHA256 mismatch; no files written')
    target.write_bytes(data)
    print(f'Verified {len(data):,} bytes at revision {REVISION}')
