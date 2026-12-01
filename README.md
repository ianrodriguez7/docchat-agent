# Docchat: a starting point for Project 4

This is our Project 3 solution. You can use it instead of your own code for
[Project 4](https://csci40.rtealwitter.com/projects/04_agents/project.html).
It has the chat loop, conversation history, and the calculate, ls, cat, and grep
tools. You'll add the editing tools and Git commits in Project 4.

Open this folder in VS Code and publish it as a new repository named `docchat-agent`.
Activate a Python 3.11+ environment, then run:

```bash
python -m pip install -r requirements.txt
python -m pip install -e .
python -m pytest --doctest-modules chat.py tools
python demo.py
chat
```

The tests and demo work without an API key. In `chat`, try `/ls .` or
`/calculate "6 * 7"`. To ask the model a question, copy `.env.example` to `.env`
and replace the placeholder with your Groq key. Keep `.env` out of Git; the
included `.gitignore` handles that.

Start with `Chat.send_message` in `chat.py`: it sends the conversation, executes
requested tools, and returns their results to the model. The `functions` dictionary
and `tool_specs` list connect those requests to the functions in `tools/`.
`tools/safe.py` contains the shared path check you'll reuse for your editing tools.

Follow the Project 4 page to create your `agent-work` branch and add `gitpython`.
Install the finished project in this same environment so the `chat` command uses
your changes.

## Example: the agent repairs `totals.py`

In the repair project, I asked `chat` to fix `total_with_tax` while preserving
the doctest. The agent called `write_file`, which changed one line:

```diff
-    return round(sum(prices) + tax_rate, 2)
+    return round(sum(prices) * (1 + tax_rate), 2)
```

The doctest report returned by `write_file`:

```
Trying:
    total_with_tax([10, 20], 0.1)
Expecting:
    33.0
ok
1 item had no tests:
    totals
1 item passed all tests:
   1 test in totals.total_with_tax
1 test in 2 items.
1 passed.
Test passed.
```

The commit, from `git log --oneline`:

```
843e19b [docchat] Apply tax as a percentage of the subtotal
6407526 Starting repair project
```
