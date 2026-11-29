"""Protect benchmark output from competing processes on Windows and Unix."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from factorial import writer_lock


class WriterLockTests(unittest.TestCase):
    def test_competing_process_and_release(self):
        code = """
import sys
from factorial import writer_lock
try:
    with writer_lock(sys.argv[1]):
        pass
except OSError:
    sys.exit(23)
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'output.lock'
            def contender():
                return subprocess.run(
                    [sys.executable, '-c', code, str(path)],
                    cwd=Path(__file__).parent, capture_output=True, text=True,
                    timeout=15, env={**os.environ, 'PYTHONUTF8': '1'},
                )
            with writer_lock(path):
                result = contender()
                self.assertEqual(result.returncode, 23, result.stderr)
            result = contender()
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_release_after_exception(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'output.lock'
            with self.assertRaisesRegex(ValueError, 'synthetic'):
                with writer_lock(path):
                    raise ValueError('synthetic')
            with writer_lock(path):
                pass
