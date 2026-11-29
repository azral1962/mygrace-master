"""Run isolated suites in disposable working copies to preserve snapshots."""
from pathlib import Path
import os, subprocess, sys, tempfile, shutil
ROOT=Path(__file__).resolve().parents[1]
SUITES=(
    ('research_minilab', Path('apps/research_minilab')),
    ('experimental_app', Path('apps/experimental_app')),
    ('lseb_v02', Path('datasets/synthetic/lseb_v02')),
    ('study_a', Path('research/paper01/study_a')),
)
failed=[]
for name, rel in SUITES:
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)/name
        shutil.copytree(ROOT/rel,work)
        print(f'=== {name} ===',flush=True)
        result=subprocess.run([sys.executable,'-m','unittest','discover','-v'],cwd=work,
                              env={**os.environ, 'PYTHONUTF8': '1'})
        if result.returncode:failed.append(name)
if failed:
    sys.exit('Failed suites: '+', '.join(failed))
