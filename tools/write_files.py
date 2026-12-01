"""Write several UTF-8 files (or patch them) and record one commit."""
from pathlib import Path
import git
from tools.commit import commit_paths, find_repo
from tools.doctests import doctests
from tools.patch import patched_text
from tools.safe import is_path_safe


def _prepare(entry, repo):
    """Return (path, new_text, None) for a valid entry, else an error."""
    path = entry['path']
    has_contents, has_diff = 'contents' in entry, 'diff' in entry
    if has_contents == has_diff:
        return None, None, f'{path}: give either contents or diff'
    target = Path(path)
    if target.is_dir() or any(parent.exists() and not parent.is_dir()
                              for parent in target.parents):
        return None, None, f'{path}: cannot write file'
    if repo.ignored(str(target.resolve())):
        return None, None, f'{path}: path is ignored by Git'
    if has_contents:
        if not isinstance(entry['contents'], str):
            return None, None, f'{path}: contents must be text'
        return path, entry['contents'], None
    if not isinstance(entry['diff'], str):
        return None, None, f'{path}: diff must be text'
    text, error = patched_text(path, entry['diff'])
    if error:
        return None, None, f'{path}: {error}'
    return path, text, None


def write_files(files, commit_message):
    r"""Write every file, make one commit, and report doctests for Python files.

    Each item in files is a dict with path and contents (or a diff).
    Every entry is checked before any file changes.

    >>> import os, tempfile
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     repo = git.Repo.init('.')
    ...     _ = repo.config_writer().set_value('user', 'name', 'Test').release()
    ...     _ = repo.config_writer().set_value('user', 'email', 't@x.org').release()
    ...     report = write_files([
    ...         {'path': 'notes/café.txt', 'contents': 'Café ☕\n'},
    ...         {'path': 'add.py', 'contents': "'''\n>>> 1 + 1\n2\n'''\n"},
    ...     ], 'add two files')
    ...     print(report.splitlines()[0])
    ...     print('Test passed.' in report)
    ...     print(Path('notes/café.txt').read_text(encoding='utf-8'), end='')
    ...     print(repo.git.log('--format=%s'))
    ...     write_files([{'path': 'ok.txt', 'contents': 'x'},
    ...                  {'path': '../bad.txt', 'contents': 'x'}], 'unsafe')
    ...     print(Path('ok.txt').exists(), len(list(repo.iter_commits())))
    ...     os.chdir(previous)
    Wrote 2 file(s) and committed "[docchat] add two files".
    True
    Café ☕
    [docchat] add two files
    'Unsafe path'
    False 1
    """
    if not isinstance(files, list) or not all(
            isinstance(entry, dict) and isinstance(entry.get('path'), str)
            for entry in files) or not files:
        return 'files must be a non-empty list of dicts with a path'
    for entry in files:
        if not is_path_safe(entry['path']):
            return 'Unsafe path'
    paths = [str(Path(entry['path'])) for entry in files]
    if len(set(paths)) != len(paths):
        return 'Each path may appear only once'
    repo = find_repo()
    if repo is None:
        return 'Not inside a Git repository'
    prepared = []
    for entry in files:
        path, text, error = _prepare(entry, repo)
        if error:
            return f'No files changed. {error}'
        prepared.append((path, text))
    for path, text in prepared:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode('utf-8'))
    message = f'[docchat] {commit_message}'
    try:
        commit_paths(repo, [path for path, _ in prepared], message)
    except git.GitCommandError as error:
        return f'Files written, but the commit failed: {error}'
    report = [f'Wrote {len(prepared)} file(s) and committed "{message}".']
    for path, _ in prepared:
        if path.endswith('.py'):
            report.append(f'\nDoctest report for {path}:\n{doctests(path)}')
    return '\n'.join(report)
