"""Check the master manifest using exact bytes, on any supported platform."""
from pathlib import Path
import hashlib
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    failed = []
    rows = (ROOT / 'MASTER_SHA256SUMS').read_text(encoding='utf-8').splitlines()
    for row in rows:
        expected, name = row.split('  ', 1)
        path = ROOT / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            failed.append(name)
    if failed:
        sys.exit('Checksum mismatch: ' + ', '.join(failed))
    print(f'PASS: {len(rows)} master checksums')


if __name__ == '__main__':
    main()
