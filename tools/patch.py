"""Check and apply a unified diff to one existing UTF-8 text file."""
import os
import posixpath
import subprocess
import tempfile
from pathlib import Path

UNSUPPORTED = ('GIT binary patch', 'Binary files ', 'rename from', 'rename to',
               'copy from', 'copy to', 'new file mode', 'deleted file mode')


def _header_name(line):
    """Return the filename from a ---/+++ line, without a timestamp."""
    return line[4:].rstrip('\r\n').split('\t')[0].strip()


def _matches(name, path, prefix):
    """Return True if a diff filename names the requested path."""
    target = posixpath.normpath(Path(path).as_posix())
    options = [name]
    if name.startswith(prefix):
        options.append(name[len(prefix):])
    return any(posixpath.normpath(option) == target for option in options)


def patched_text(path, diff):
    r"""Return (new_text, None) if the diff applies, else (None, error).

    Nothing on disk changes; the patch is tried on a temporary copy.

    >>> import os, tempfile
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     _ = Path('n.txt').write_text('one\ntwo\nthree\nfour\nfive\nsix\n')
    ...     diff = ('--- a/n.txt\n+++ b/n.txt\n'
    ...             '@@ -1,2 +1,2 @@\n-one\n+ONE\n two\n'
    ...             '@@ -5,2 +5,2 @@\n five\n-six\n+SIX\n')
    ...     print(patched_text('n.txt', diff)[0], end='')
    ...     print(patched_text('other.txt', diff)[1])
    ...     print(patched_text('n.txt', diff.replace(' two', ' TWO'))[1][:20])
    ...     os.chdir(previous)
    ONE
    two
    three
    four
    five
    SIX
    Patch target must be an existing file
    Patch does not apply
    """
    target = Path(path)
    if not target.is_file():
        return None, 'Patch target must be an existing file'
    try:
        original = target.read_bytes()
        original.decode('utf-8')
    except (OSError, UnicodeError):
        return None, 'Patch target must be UTF-8 text'
    lines = diff.splitlines(keepends=True)
    if any(line.startswith(UNSUPPORTED) for line in lines):
        return None, 'Only edits to existing text files are supported'
    hunks = []
    headers = 0
    in_hunk = False
    for index, line in enumerate(lines):
        following = lines[index + 1] if index + 1 < len(lines) else ''
        if line.startswith('--- ') and following.startswith('+++ '):
            old, new = _header_name(line), _header_name(following)
            if not (_matches(old, path, 'a/') and _matches(new, path, 'b/')):
                return None, 'Diff filenames must match the requested file'
            headers += 1
            in_hunk = False
        elif line.startswith('+++ ') and not in_hunk:
            continue
        elif line.startswith('@@'):
            in_hunk = True
            hunks.append(line)
        elif in_hunk and line[:1] in (' ', '-', '+', '\\', '\n', '\r'):
            hunks.append(line)
        else:
            in_hunk = False
    if headers != 1 or not any(line.startswith('@@') for line in hunks):
        return None, 'Diff needs one ---/+++ header for this file and a hunk'
    body = ''.join(hunks)
    if not body.endswith('\n'):
        body += '\n'
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / 'file'
        copy.write_bytes(original)
        environment = dict(os.environ, GIT_CEILING_DIRECTORIES=str(Path(folder).parent))
        result = subprocess.run(
            ['git', 'apply', '--recount', '--unidiff-zero', '--whitespace=nowarn', '-'],
            input='--- a/file\n+++ b/file\n' + body, cwd=folder, env=environment,
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            return None, 'Patch does not apply: ' + result.stderr.strip()
        try:
            return copy.read_bytes().decode('utf-8'), None
        except UnicodeError:
            return None, 'Patched file is not UTF-8 text'
