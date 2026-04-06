"""
history.py
----------
Saves and loads grading history to a local JSON file.
Lets you track how your commit message quality improves over time.
"""

import json
import os
from datetime import datetime
from config import HISTORY_FILE, MAX_HISTORY


def save(commit_message: str, result: dict) -> None:
    """Appends a grading result to the history file."""
    history = load()

    entry = {
        "timestamp":      datetime.now().isoformat(timespec="seconds"),
        "commit_message": commit_message,
        "score":          result.get("score"),
        "grade":          result.get("grade"),
        "suggestion":     result.get("suggestion"),
        "issues":         result.get("issues", []),
    }

    history.append(entry)

    # Keep only the most recent MAX_HISTORY entries
    if len(history) > MAX_HISTORY:
        history = history[-MAX_HISTORY:]

    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)


def load() -> list:
    """Returns grading history as a list of dicts. Empty list if no history."""
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def print_history(n: int = 10) -> None:
    """Prints the last n grading results."""
    history = load()

    if not history:
        print("No grading history found.")
        return

    recent = history[-n:][::-1]   # most recent first

    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    RED    = "\033[91m"
    DIM    = "\033[2m"

    def score_color(s):
        if s >= 8: return GREEN
        if s >= 5: return YELLOW
        return RED

    print()
    print(f"{BOLD}  Last {len(recent)} graded commits:{RESET}")
    print(f"  {'─' * 60}")

    for entry in recent:
        score = entry.get("score", "?")
        grade = entry.get("grade", "?")
        msg   = entry.get("commit_message", "")
        ts    = entry.get("timestamp", "")
        c     = score_color(score) if isinstance(score, int) else ""

        print(f"  {c}{BOLD}{score}/10  {grade}{RESET}  {msg}  {DIM}({ts}){RESET}")

    print()

    # Summary stats
    scores = [e["score"] for e in history if isinstance(e.get("score"), int)]
    if scores:
        avg = sum(scores) / len(scores)
        print(f"  {BOLD}All-time average: {avg:.1f}/10{RESET}  ({len(scores)} commits graded)")
        print()


def clear_history() -> None:
    if os.path.exists(HISTORY_FILE):
        os.remove(HISTORY_FILE)
        print("History cleared.")
    else:
        print("No history file found.")
