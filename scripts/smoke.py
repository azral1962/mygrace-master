"""Exercise entry points in disposable copies, without real inference or data."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
ENV = {**os.environ, 'PYTHONUTF8': '1', 'MYGRACE_MODEL': ''}


def run(work, *args):
    result = subprocess.run([sys.executable, *args], cwd=work, env=ENV,
                            capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise RuntimeError(f'{args[0]} failed:\n{result.stdout}\n{result.stderr}')
    print(f'PASS {work.name}: {" ".join(args)}', flush=True)


def main():
    with tempfile.TemporaryDirectory(prefix='mygrace-smoke-') as tmp:
        base = Path(tmp)
        lab = base / 'research_minilab'
        app = base / 'experimental_app'
        shutil.copytree(ROOT / 'apps/research_minilab', lab)
        shutil.copytree(ROOT / 'apps/experimental_app', app)
        run(lab, 'benchmark.py')
        run(lab, 'dashboard.py')
        if 'MyGRACE Research Mini Lab' not in (lab / 'minilab.html').read_text(encoding='utf-8'):
            raise AssertionError('Dashboard was not generated')
        run(lab, 'factorial.py', '--backend', 'fixture', '--limit', '1',
            '--out', 'smoke.jsonl')
        rows = [json.loads(line) for line in (lab / 'smoke.jsonl').read_text(encoding='utf-8').splitlines()]
        if len(rows) != 8 or any(row['status'] != 'ok' for row in rows):
            raise AssertionError('Expected eight successful fixture configurations')
        run(app, 'secure_rehearsal.py')
        # The production entry point currently binds a fixed loopback port.
        # Wait for its own readiness message before inspecting HTTP output.
        with (base / 'server.log').open('w+', encoding='utf-8') as log:
            server = subprocess.Popen(
                [sys.executable, 'secure_app.py', '--participant', 'SYN-001',
                 '--period', '1', '--condition', 'H2', '--topic', 'X'],
                cwd=app,
                env={**ENV, 'TMP': str(base), 'TEMP': str(base), 'TMPDIR': str(base)},
                stdout=log, stderr=log,
            )
            try:
                deadline = time.monotonic() + 15
                while True:
                    if server.poll() is not None:
                        raise RuntimeError('Secure application exited before readiness; check port 8765')
                    log.seek(0)
                    if 'Operator access code:' in log.read():
                        break
                    if time.monotonic() >= deadline:
                        raise TimeoutError('Secure application did not become ready')
                    time.sleep(0.1)
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open('http://127.0.0.1:8765/', timeout=5) as response:
                    if response.status != 200 or 'Kode akses operator' not in response.read().decode('utf-8'):
                        raise AssertionError('Expected local access page')
                    if response.headers.get('Cache-Control') != 'no-store':
                        raise AssertionError('Expected no-store response')
                print('PASS experimental_app: secure_app.py startup and access page', flush=True)
            finally:
                if server.poll() is None:
                    server.terminate()
                server.wait(timeout=10)

        # Verify durable --vault-dir initialization, recovery code output, and restart with --rotate-key.
        vault_dir = base / 'durable-vault'
        rec_file = base / 'recovery.txt'
        durable_env = {**ENV, 'TMP': str(base), 'TEMP': str(base), 'TMPDIR': str(base),
                       'MYGRACE_VAULT_PASSPHRASE': 'smoke-test-passphrase-090'}
        for label, extra in [
            ('durable init', ['--recovery-code-out', str(rec_file)]),
            ('durable restart + key rotation', ['--rotate-key']),
        ]:
            with (base / f'durable-{label[:4]}.log').open('w+', encoding='utf-8') as dlog:
                dserver = subprocess.Popen(
                    [sys.executable, 'secure_app.py', '--participant', 'SYN-001',
                     '--period', '1', '--condition', 'H2', '--topic', 'X',
                     '--vault-dir', str(vault_dir), '--port', '0', *extra],
                    cwd=app, env=durable_env, stdout=dlog, stderr=dlog,
                )
                try:
                    deadline = time.monotonic() + 15
                    url = None
                    while True:
                        if dserver.poll() is not None:
                            dlog.seek(0)
                            raise RuntimeError(f'Durable server ({label}) exited early:\n{dlog.read()}')
                        dlog.seek(0)
                        text = dlog.read()
                        if 'Operator access code:' in text:
                            for line in text.splitlines():
                                if line.startswith('Synthetic-only: http://127.0.0.1:'):
                                    url = line.split('Synthetic-only: ', 1)[1].strip()
                            break
                        if time.monotonic() >= deadline:
                            raise TimeoutError(f'Durable server ({label}) readiness timeout')
                        time.sleep(0.1)
                    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                    with opener.open(url + '/', timeout=5) as response:
                        if response.status != 200 or 'Kode akses operator' not in response.read().decode('utf-8'):
                            raise AssertionError(f'Expected local access page for {label}')
                    print(f'PASS experimental_app: secure_app.py {label}', flush=True)
                finally:
                    if dserver.poll() is None:
                        dserver.terminate()
                    dserver.wait(timeout=10)
        if not rec_file.is_file() or not rec_file.read_text(encoding='utf-8').strip().startswith('MGR-'):
            raise AssertionError('Expected recovery code output file during durable init')
    print('Smoke checks passed. Synthetic fixtures only; no browser or real LLM evaluation.')


if __name__ == '__main__':
    main()
