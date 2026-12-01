"""Run a file's doctests in a separate Python process."""
import os
import subprocess
import sys
from tools.safe import is_path_safe


def run_doctests(path):
    """Return the finished doctest process, even when tests fail.

    Bytecode caching is off so a quick edit is never tested against a
    stale .pyc file.

    >>> import os, tempfile
    >>> from pathlib import Path
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     _ = Path('bad.py').write_text("'''\\n>>> 1 + 1\\n3\\n'''\\n")
    ...     run_doctests('bad.py').returncode
    ...     os.chdir(previous)
    1
    """
    return subprocess.run(
        [sys.executable, '-m', 'doctest', '--verbose', path],
        capture_output=True, text=True, check=False,
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'),
    )


def doctests(path):
    """Return the verbose doctest report, including any failures.

    >>> import os, tempfile
    >>> from pathlib import Path
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     _ = Path('good.py').write_text("'''\\n>>> 1 + 1\\n2\\n'''\\n")
    ...     _ = Path('bad.py').write_text("'''\\n>>> 1 + 1\\n3\\n'''\\n")
    ...     print(doctests('good.py').strip().splitlines()[-1])
    ...     print('Failed example' in doctests('bad.py'))
    ...     os.chdir(previous)
    Test passed.
    True
    >>> doctests('/etc/passwd')
    'Unsafe path'
    >>> doctests('../outside.py')
    'Unsafe path'
    """
    if not is_path_safe(path):
        return 'Unsafe path'
    result = run_doctests(path)
    return result.stdout + result.stderr
