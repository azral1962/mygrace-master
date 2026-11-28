"""Run isolated suites in disposable working copies to preserve snapshots."""
from pathlib import Path
import subprocess, sys, tempfile, shutil
ROOT=Path(__file__).resolve().parents[1]
for name in ('research_minilab','experimental_app'):
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)/name
        shutil.copytree(ROOT/'apps'/name,work)
        print(f'=== {name} ===',flush=True)
        subprocess.run([sys.executable,'-m','unittest','discover','-v'],cwd=work,check=True)
