"""Ask the agent to fix failing doctests, checking its work each round."""
import ast
import doctest
from collections import Counter
from pathlib import Path
from tools.doctests import run_doctests
from tools.safe import is_path_safe


def doctest_examples(source):
    r"""Return each doctest example's source, expected output, and options.

    Docstrings are read with ast, so the file is never executed.

    >>> doctest_examples("def f():\n    '''\n    >>> f()\n    1\n    '''\n")
    [('f()\n', '1\n', ())]
    """
    parser = doctest.DocTestParser()
    try:
        tree = ast.parse(source)
        docstrings = [ast.get_docstring(node) for node in ast.walk(tree)
                      if isinstance(node, (ast.Module, ast.ClassDef,
                                           ast.FunctionDef, ast.AsyncFunctionDef))]
    except SyntaxError:
        docstrings = [source]
    return [(example.source, example.want, tuple(sorted(example.options.items())))
            for text in docstrings if text
            for example in parser.get_examples(text)]


def tests_preserved(original, path):
    """Return True if every original example is still in the file, unchanged.

    >>> tests_preserved([('f()\\n', '1\\n', ())], 'missing.py')
    False
    """
    try:
        current = doctest_examples(Path(path).read_text(encoding='utf-8'))
    except (OSError, UnicodeError):
        return False
    return not Counter(original) - Counter(current)


def repair(chat, path, max_rounds=5):
    r"""Let the agent fix path until its doctests pass; return True on success.

    Success is decided by the doctest exit status, never by the model's reply.
    If an attempt changes or removes an original test, the file is restored
    to its contents from before that attempt and repair returns False.

    >>> import os, tempfile
    >>> from unittest.mock import MagicMock
    >>> previous = os.getcwd()
    >>> folder = tempfile.TemporaryDirectory()
    >>> os.chdir(folder.name)
    >>> broken = "def two():\n    '''\n    >>> two()\n    2\n    '''\n    return 3\n"
    >>> _ = Path('two.py').write_text(broken)
    >>> chat = MagicMock()

    Zero rounds checks the tests but never calls the model.

    >>> repair(chat, 'two.py', max_rounds=0), chat.send_message.called
    (False, False)

    A fix that keeps the tests succeeds.

    >>> chat.send_message.side_effect = lambda text: Path('two.py').write_text(
    ...     broken.replace('return 3', 'return 2'))
    >>> repair(chat, 'two.py'), 'two.py' in chat.send_message.call_args[0][0]
    (True, True)

    Passing tests skip the model entirely.

    >>> chat.reset_mock()
    >>> repair(chat, 'two.py'), chat.send_message.called
    (True, False)

    Changing an expected answer is caught, and the file is restored.

    >>> _ = Path('two.py').write_text(broken)
    >>> chat.send_message.side_effect = lambda text: Path('two.py').write_text(
    ...     broken.replace('    2\n', '    3\n'))
    >>> repair(chat, 'two.py'), Path('two.py').read_text() == broken
    (False, True)

    Attempts that never work stop after max_rounds.

    >>> chat.reset_mock()
    >>> chat.send_message.side_effect = None
    >>> repair(chat, 'two.py', max_rounds=2), chat.send_message.call_count
    (False, 2)
    >>> repair(chat, '../two.py')
    False
    >>> os.chdir(previous)
    >>> folder.cleanup()
    """
    if not is_path_safe(path):
        return False
    try:
        original = doctest_examples(Path(path).read_text(encoding='utf-8'))
    except (OSError, UnicodeError):
        return False
    result = run_doctests(path)
    for _ in range(max_rounds):
        if result.returncode == 0:
            return True
        before = Path(path).read_bytes()
        chat.send_message(
            f'The doctests in {path} are failing. Fix the code so they pass, using '
            'your editing tools. Do not change, add to, or remove any doctest '
            f'examples or expected outputs.\n\nDoctest report:\n'
            f'{result.stdout}{result.stderr}'
        )
        if not tests_preserved(original, path):
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_bytes(before)
            return False
        result = run_doctests(path)
    return result.returncode == 0
