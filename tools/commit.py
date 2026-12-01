"""Shared Git helpers for the editing tools."""
import os
import git


def find_repo():
    """Return the Git repository containing the working directory, or None.

    >>> import tempfile
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     print(find_repo())
    ...     _ = git.Repo.init('.')
    ...     find_repo() is not None
    ...     os.chdir(previous)
    None
    True
    """
    try:
        return git.Repo('.', search_parent_directories=True)
    except (git.InvalidGitRepositoryError, git.NoSuchPathError):
        return None


def commit_paths(repo, paths, message):
    """Stage only the given paths and record exactly one commit.

    Paths Git doesn't know about (untracked files that were deleted) are
    skipped. Other changes already staged by the user are left out.

    >>> import tempfile
    >>> from pathlib import Path
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     repo = git.Repo.init('.')
    ...     _ = repo.config_writer().set_value('user', 'name', 'Test').release()
    ...     _ = repo.config_writer().set_value('user', 'email', 't@x.org').release()
    ...     _ = Path('a.txt').write_text('a')
    ...     _ = Path('other.txt').write_text('not mine')
    ...     commit_paths(repo, ['a.txt'], '[docchat] add a')
    ...     print(repo.git.log('-1', '--format=%s', '--name-only'))
    ...     os.chdir(previous)
    [docchat] add a
    <BLANKLINE>
    a.txt
    """
    full = [os.path.abspath(path) for path in paths]
    known = [path for path in full
             if os.path.lexists(path) or repo.git.ls_files('--', path)]
    if known:
        repo.git.add('-A', '--', *known)
    repo.git.commit('--allow-empty', '-m', message, '--only', '--', *known)
