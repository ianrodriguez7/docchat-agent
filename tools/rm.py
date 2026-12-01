"""Delete files matching a path or glob, then commit the deletion."""
import glob
import os
import git
from tools.commit import commit_paths, find_repo
from tools.safe import is_path_safe


def rm(path):
    r"""Delete matching files and commit; with no matches, change nothing.

    >>> import tempfile
    >>> from pathlib import Path
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     repo = git.Repo.init('.')
    ...     _ = repo.config_writer().set_value('user', 'name', 'Test').release()
    ...     _ = repo.config_writer().set_value('user', 'email', 't@x.org').release()
    ...     for name in ['a.log', 'b.log', 'keep.txt']:
    ...         _ = Path(name).write_text(name)
    ...     _ = repo.git.add('.')
    ...     _ = repo.git.commit('-m', 'start')
    ...     print(rm('*.log'))
    ...     print(sorted(os.listdir('.')))
    ...     print(repo.git.log('-1', '--format=%s', '--name-status').replace('\t', ' '))
    ...     print(rm('*.csv'), len(list(repo.iter_commits())))
    ...     os.chdir(previous)
    Deleted 2 file(s) and committed "[docchat] rm *.log":
    a.log
    b.log
    ['.git', 'keep.txt']
    [docchat] rm *.log
    <BLANKLINE>
    D a.log
    D b.log
    No files matched 2
    >>> rm('../outside/*')
    'Unsafe path'
    """
    if not is_path_safe(path):
        return 'Unsafe path'
    matches = [name for name in sorted(glob.glob(path))
               if is_path_safe(name) and (os.path.isfile(name) or os.path.islink(name))]
    if not matches:
        return 'No files matched'
    repo = find_repo()
    if repo is None:
        return 'Not inside a Git repository'
    for name in matches:
        os.remove(name)
    message = f'[docchat] rm {path}'
    try:
        commit_paths(repo, matches, message)
    except git.GitCommandError as error:
        return f'Files deleted, but the commit failed: {error}'
    return f'Deleted {len(matches)} file(s) and committed "{message}":\n' + '\n'.join(matches)
