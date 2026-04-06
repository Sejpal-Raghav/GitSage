# commit-grader

A CLI tool that grades git commit messages against the actual diff using a local LLM (Ollama).

Returns a score, per-criterion breakdown, detected issues, and a suggested rewrite.
Can also run automatically as a git hook — blocking commits that score below your threshold.

---

## Setup

```bash
git clone https://github.com/your-username/commit-grader
cd commit-grader
pip install -r requirements.txt
```

Requires [Ollama](https://ollama.com) running locally:

```bash
ollama pull llama3      # or mistral, phi3, gemma, etc.
ollama serve
```

Change the model in `config.py` if needed:
```python
MODEL = "llama3"
```

---

## Usage

### Grade the last commit in your repo
```bash
python cli.py --last-commit
```

### Pipe a diff
```bash
git diff HEAD~1 | python cli.py -m "fix login bug"
```

### Use a saved diff file
```bash
python cli.py --diff changes.diff -m "refactor auth module"
```

### View grading history
```bash
python cli.py --history
python cli.py --history --n 20    # show last 20
python cli.py --history --clear   # clear history
```

---

## Git Hook (Auto-grade on every commit)

Install the hook into any repo:

```bash
# Install in current repo
python install_hook.py

# Install in a specific repo
python install_hook.py --repo /path/to/your/repo

# Uninstall
python install_hook.py --uninstall
```

Once installed, every `git commit` will automatically grade your message.
Commits scoring below `MIN_PASS_SCORE` (default: 6) are blocked.

To bypass for a single commit:
```bash
git commit --no-verify
```

---

## Example Output

```
────────────────────────────────────────────────────────
  commit-grader results
────────────────────────────────────────────────────────

  Message  :  fix bug
  Score    :  3/10   Grade: D

  Breakdown:
    Clarity        ████░░░░░░░░░░░░░░░░  3/10
    Specificity    ██░░░░░░░░░░░░░░░░░░  2/10
    Conventional   ███░░░░░░░░░░░░░░░░░  3/10
    Scope          ██░░░░░░░░░░░░░░░░░░  2/10
    Length         █████░░░░░░░░░░░░░░░  5/10

  Issues:
    ✗  Too vague — doesn't describe what was fixed
    ✗  No scope specified
    ✗  Doesn't follow conventional commits format

  Suggested:
    ✓  fix(auth): resolve null pointer on missing JWT token

  Why:
    The original message gives no context about what
    broke or where. The suggestion follows conventional
    commits, names the module, and describes the actual
    problem fixed.

  ✗  BLOCKED — score 3 is below minimum (6)
────────────────────────────────────────────────────────
```

---

## Configuration

All settings live in `config.py`:

| Setting | Default | Description |
|---|---|---|
| `MODEL` | `"llama3"` | Ollama model to use |
| `OLLAMA_URL` | `http://localhost:11434/...` | Ollama endpoint |
| `MIN_PASS_SCORE` | `6` | Commits below this score are blocked by the hook |
| `WARN_SCORE` | `7` | Commits below this score get a warning |
| `TIMEOUT` | `60` | Seconds before Ollama request times out |
| `MAX_HISTORY` | `100` | Max entries kept in history file |

---

## Project Structure

```
commit-grader/
├── grader.py          # LLM call, prompt, response parsing
├── cli.py             # CLI interface + output formatting
├── hook.py            # git commit-msg hook logic
├── install_hook.py    # installs/uninstalls the hook in a target repo
├── history.py         # save/load grading history to JSON
├── config.py          # all settings in one place
├── tests/
│   ├── test_grader.py
│   └── test_history.py
├── requirements.txt
└── README.md
```

---

## Running Tests

```bash
pytest tests/
```

All tests mock Ollama — no real LLM needed to run them.

---

## Tech Stack

`Python · Ollama · Requests · FastAPI-free · pytest`
