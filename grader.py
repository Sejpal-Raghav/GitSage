"""
grader.py
---------
Handles everything to do with sending the diff + commit message to Ollama
and parsing the structured response back.
"""

import json
import requests
from config import OLLAMA_URL, MODEL, TIMEOUT


# ── Prompt ─────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """
You are a senior software engineer reviewing git commit messages.
You will receive a git diff and a commit message written for it.

Score the commit message 1-10 on these five criteria:
  1. Clarity       — easy to understand what changed?
  2. Specificity   — describes WHAT and WHY, not just "fixed stuff"?
  3. Conventional  — follows conventional commits? (feat/fix/chore/refactor/docs/test/style/ci)
  4. Scope         — mentions the affected module/area in parens e.g. fix(auth)?
  5. Length        — subject line under 72 chars, not too short either (min ~10 chars)

Scoring guide:
  9-10 : Perfect. Follows convention, specific, scoped, clear.
  7-8  : Good. Minor issues only.
  5-6  : Passable but vague or missing convention.
  3-4  : Too generic (e.g. "fix bug", "update", "changes").
  1-2  : Useless (e.g. "wip", "asdf", empty-ish).

Respond ONLY with a valid raw JSON object. No explanation outside the JSON.
No markdown fences. No preamble. Raw JSON only.

Required format:
{
  "score": <integer 1-10>,
  "grade": <"A" | "B" | "C" | "D" | "F">,
  "criteria": {
    "clarity":      <integer 1-10>,
    "specificity":  <integer 1-10>,
    "conventional": <integer 1-10>,
    "scope":        <integer 1-10>,
    "length":       <integer 1-10>
  },
  "issues": [<short issue string>, ...],
  "suggestion": "<improved commit message>",
  "explanation": "<2-3 sentences explaining why the suggestion is better>"
}
""".strip()


def _build_prompt(diff: str, commit_message: str) -> str:
    # Truncate huge diffs — LLMs don't need 10k lines to grade a message
    if len(diff) > 4000:
        diff = diff[:4000] + "\n... [diff truncated for brevity]"

    return f"""Git Diff:
{diff}

Commit Message:
{commit_message}

Evaluate the commit message against the diff and return the JSON."""


# ── LLM call ───────────────────────────────────────────────────────────────────

def grade(diff: str, commit_message: str) -> dict:
    """
    Sends diff + commit message to Ollama.
    Returns a parsed dict with score, grade, criteria, issues, suggestion, explanation.
    Raises RuntimeError on connection failure or bad response.
    """
    payload = {
        "model":   MODEL,
        "system":  SYSTEM_PROMPT,
        "prompt":  _build_prompt(diff, commit_message),
        "stream":  False,
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=TIMEOUT)
        response.raise_for_status()
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "Cannot connect to Ollama. Is it running?\n"
            "Start it with:  ollama serve"
        )
    except requests.exceptions.Timeout:
        raise RuntimeError(
            f"Ollama timed out after {TIMEOUT}s. "
            "Try a smaller/faster model or increase TIMEOUT in config.py."
        )
    except requests.exceptions.HTTPError as e:
        raise RuntimeError(f"Ollama returned HTTP error: {e}")

    raw = response.json().get("response", "").strip()

    # Strip markdown fences — some models ignore "no fences" instructions
    raw = (
        raw
        .removeprefix("```json")
        .removeprefix("```")
        .removesuffix("```")
        .strip()
    )

    if not raw:
        raise RuntimeError("Model returned an empty response.")

    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        raise RuntimeError(
            f"Model returned non-JSON output. Raw response:\n{raw[:300]}"
        )

    _validate(result)
    return result


# ── Validation ─────────────────────────────────────────────────────────────────

def _validate(result: dict) -> None:
    """Checks required fields are present and within expected ranges."""
    required = ["score", "grade", "criteria", "issues", "suggestion", "explanation"]
    missing = [k for k in required if k not in result]
    if missing:
        raise RuntimeError(f"Model response missing fields: {missing}")

    score = result["score"]
    if not isinstance(score, int) or not (1 <= score <= 10):
        raise RuntimeError(f"Invalid score value: {score!r}. Expected int 1-10.")
