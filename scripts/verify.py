"""Run isolated suites in disposable working copies to preserve snapshots."""
from pathlib import Path
import os, subprocess, sys, tempfile, shutil
ROOT=Path(__file__).resolve().parents[1]
failed=[]
for name in ('research_minilab','experimental_app'):
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)/name
        shutil.copytree(ROOT/'apps'/name,work)
        print(f'=== {name} ===',flush=True)
        result=subprocess.run([sys.executable,'-m','unittest','discover','-v'],cwd=work,
                              env={**os.environ, 'PYTHONUTF8': '1'})
        if result.returncode:failed.append(name)
if failed:
    sys.exit('Failed suites: '+', '.join(failed))
