"""Write (or patch) one UTF-8 file and commit it."""
from tools.write_files import write_files


def write_file(path, contents=None, commit_message='', diff=None):
    r"""Write contents (or apply a diff), commit, and report doctests.

    >>> import os, tempfile, git
    >>> from pathlib import Path
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     repo = git.Repo.init('.')
    ...     _ = repo.config_writer().set_value('user', 'name', 'Test').release()
    ...     _ = repo.config_writer().set_value('user', 'email', 't@x.org').release()
    ...     report = write_file('bad.py', "'''\n>>> 2 + 2\n5\n'''\n", 'add test')
    ...     print(report.splitlines()[0])
    ...     print('***Test Failed***' in report)
    ...     diff = '--- a/bad.py\n+++ b/bad.py\n@@ -2,2 +2,2 @@\n >>> 2 + 2\n-5\n+4\n'
    ...     print(write_file('bad.py', commit_message='fix', diff=diff).splitlines()[-1])
    ...     print(Path('bad.py').read_text().splitlines()[2])
    ...     print(repo.git.log('--format=%s'))
    ...     os.chdir(previous)
    Wrote 1 file(s) and committed "[docchat] add test".
    True
    Test passed.
    4
    [docchat] fix
    [docchat] add test
    >>> write_file('/tmp/x.txt', 'x', 'absolute')
    'Unsafe path'
    """
    entry = {'path': path}
    if contents is not None:
        entry['contents'] = contents
    if diff is not None:
        entry['diff'] = diff
    return write_files([entry], commit_message)
