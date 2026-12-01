"""A terminal assistant that can read files and run four local tools."""
import argparse
import json
import os
import shlex
import sys
from pathlib import Path

import git
from dotenv import load_dotenv
from groq import Groq
from tools.calculate import calculate
from tools.ls import ls
from tools.cat import cat
from tools.grep import grep
from tools.doctests import doctests
from tools.write_file import write_file
from tools.write_files import write_files
from tools.rm import rm

functions = {'calculate': calculate, 'ls': ls, 'cat': cat, 'grep': grep,
             'doctests': doctests, 'write_file': write_file,
             'write_files': write_files, 'rm': rm}
tool_specs = [
    {'type': 'function', 'function': {
        'name': 'calculate', 'description': 'Evaluate an arithmetic expression.',
        'parameters': {'type': 'object', 'properties': {
            'expression': {'type': 'string'}}, 'required': ['expression']}}},
    {'type': 'function', 'function': {
        'name': 'ls', 'description': 'List a folder inside the working directory.',
        'parameters': {'type': 'object', 'properties': {'path': {'type': 'string'}}}}},
    {'type': 'function', 'function': {
        'name': 'cat', 'description': 'Read a UTF-8 text file.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}}, 'required': ['path']}}},
    {'type': 'function', 'function': {
        'name': 'grep', 'description': 'Find matching lines in files selected by a glob.',
        'parameters': {'type': 'object', 'properties': {
            'regex': {'type': 'string'}, 'path': {'type': 'string'}},
            'required': ['regex', 'path']}}},
    {'type': 'function', 'function': {
        'name': 'doctests',
        'description': 'Run the verbose doctests in a Python file and return the report.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}}, 'required': ['path']}}},
    {'type': 'function', 'function': {
        'name': 'write_file',
        'description': ('Write a UTF-8 text file and commit it. Returns the doctest '
                        'report for Python files. To edit an existing file, you may '
                        'give a unified diff instead of the full contents.'),
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'},
            'contents': {'type': 'string', 'description': 'The whole new file.'},
            'commit_message': {'type': 'string'},
            'diff': {'type': 'string',
                     'description': 'A unified diff for this file, instead of contents.'}},
            'required': ['path', 'commit_message']}}},
    {'type': 'function', 'function': {
        'name': 'write_files',
        'description': ('Write several UTF-8 text files in one commit. Returns the '
                        'doctest report for every Python file. Each file gives its '
                        'full contents or a unified diff.'),
        'parameters': {'type': 'object', 'properties': {
            'files': {'type': 'array', 'items': {'type': 'object', 'properties': {
                'path': {'type': 'string'}, 'contents': {'type': 'string'},
                'diff': {'type': 'string'}}, 'required': ['path']}},
            'commit_message': {'type': 'string'}},
            'required': ['files', 'commit_message']}}},
    {'type': 'function', 'function': {
        'name': 'rm', 'description': 'Delete files matching a path or glob and commit.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}}, 'required': ['path']}}},
]


def is_repository_root():
    """Return True if the current folder is the root of a Git working tree.

    >>> import os, tempfile
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     print(is_repository_root())
    ...     _ = git.Repo.init('.')
    ...     print(is_repository_root())
    ...     os.mkdir('sub')
    ...     os.chdir('sub')
    ...     print(is_repository_root())
    ...     os.chdir(previous)
    False
    True
    False
    """
    try:
        repo = git.Repo('.')
    except (git.InvalidGitRepositoryError, git.NoSuchPathError):
        return False
    return (repo.working_tree_dir is not None
            and Path(repo.working_tree_dir).resolve() == Path.cwd().resolve())


class Chat:
    """Keep the history, including tool requests and results.

    >>> Chat().messages
    []
    >>> from unittest.mock import MagicMock, patch
    >>> reply = MagicMock(content='Ready', tool_calls=None)
    >>> reply.model_dump.return_value = {'role': 'assistant', 'content': 'Ready'}
    >>> client = MagicMock()
    >>> client.chat.completions.create.return_value.choices = [MagicMock(message=reply)]
    >>> conversation = Chat()
    >>> with patch(__name__ + '.Groq', return_value=client):
    ...     conversation.send_message('Hello')
    'Ready'
    >>> conversation.messages
    [{'role': 'user', 'content': 'Hello'}, {'role': 'assistant', 'content': 'Ready'}]
    """

    def __init__(self):
        """Start a conversation, including AGENTS.md if the folder has one.

        >>> import os, tempfile
        >>> previous = os.getcwd()
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     os.chdir(folder)
        ...     _ = Path('AGENTS.md').write_text('Keep the doctests.')
        ...     print(Chat().messages)
        ...     os.chdir(previous)
        [{'role': 'system', 'content': 'Keep the doctests.'}]
        """
        self.messages = []
        if Path('AGENTS.md').is_file():
            self.messages.append({'role': 'system', 'content': cat('AGENTS.md')})

    def send_message(self, text):
        """Run tool requests until the model answers; see the class example."""
        load_dotenv()
        client = Groq()
        self.messages.append({'role': 'user', 'content': text})
        while True:
            completion = client.chat.completions.create(
                model=os.getenv('GROQ_MODEL', 'openai/gpt-oss-20b'),
                messages=self.messages, tools=tool_specs,
            )
            message = completion.choices[0].message
            self.messages.append(message.model_dump(exclude_none=True))
            if not message.tool_calls:
                return message.content
            for call in message.tool_calls:
                try:
                    arguments = json.loads(call.function.arguments)
                    result = functions[call.function.name](**arguments)
                except (KeyError, ValueError, TypeError, OSError) as error:
                    result = f'Tool error: {error}'
                self.messages.append({
                    'role': 'tool', 'tool_call_id': call.id, 'content': str(result),
                })


def repl():
    """Run manual commands without an API key, or send questions to the model.

    >>> from unittest.mock import patch
    >>> with patch('builtins.input', side_effect=['/calculate "6 * 7"', EOFError]):
    ...     repl()
    42
    >>> with patch('builtins.input', side_effect=KeyboardInterrupt):
    ...     repl()
    """
    chat = Chat()
    try:
        while True:
            text = input('chat> ')
            if text.startswith('/'):
                name, *arguments = shlex.split(text[1:])
                try:
                    result = functions[name](*arguments)
                except (KeyError, ValueError, TypeError, OSError) as error:
                    result = f'Tool error: {error}'
                print(result)
                chat.messages.append({'role': 'user', 'content': text})
                chat.messages.append({'role': 'assistant', 'content': str(result)})
            else:
                print(chat.send_message(text))
    except (EOFError, KeyboardInterrupt):
        return


def main():
    """Support one question on the command line or an interactive session.

    >>> import sys
    >>> from unittest.mock import patch
    >>> with patch.object(sys, 'argv', ['chat']), patch(__name__ + '.repl') as loop:
    ...     main()
    ...     loop.assert_called_once()

    Outside the root of a Git working tree, it stops before the model.

    >>> import os, tempfile
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder, patch(__name__ + '.Groq') as api:
    ...     os.chdir(folder)
    ...     try:
    ...         main()
    ...     except SystemExit as stop:
    ...         print('exit code', stop.code)
    ...     os.chdir(previous)
    ...     print(api.called)
    exit code 1
    False
    """
    if not is_repository_root():
        print('Error: run chat from the root of a Git working tree.', file=sys.stderr)
        sys.exit(1)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('message', nargs='?')
    args = parser.parse_args()
    if args.message:
        print(Chat().send_message(args.message))
    else:
        repl()


if __name__ == '__main__':
    main()
