#!/usr/bin/env python3
"""
hook.py — git commit-msg hook

This script is invoked automatically by git after you write a commit message.
It grades the message against the staged diff and blocks the commit if the
score is below MIN_PASS_SCORE (set in config.py).

You don't run this directly. Install it with:
    python install_hook.py

How it works:
  1. Git passes the path to the commit message file as sys.argv[1]
  2. This script reads the message from that file
  3. Gets the staged diff via `git diff --cached`
  4. Grades it via Ollama
  5. Prints the result
  6. Exits 0 (allow) or 1 (block) based on the score
"""

import subprocess
import sys
import os

# Make sure imports work when run from .git/hooks/
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import grader
import history as hist
from config import MIN_PASS_SCORE, WARN_SCORE


RESET  = "\033[0m"
BOLD   = "\033[1m"
RED    = "\033[91m"
YELLOW = "\033[93m"
GREEN  = "\033[92m"
CYAN   = "\033[96m"
DIM    = "\033[2m"


def _score_color(s):
    if s >= 8: return GREEN
    if s >= 5: return YELLOW
    return RED


def main():
    # git passes the commit message file path as the first argument
    if len(sys.argv) < 2:
        print(f"{RED}[commit-grader] Error: no commit message file path provided.{RESET}")
        sys.exit(1)

    msg_file = sys.argv[1]

    try:
        with open(msg_file, "r") as f:
            commit_message = f.read().strip()
    except OSError as e:
        print(f"{RED}[commit-grader] Could not read commit message file: {e}{RESET}")
        sys.exit(1)

    # Skip grading for merge commits, fixups, etc.
    if (
        commit_message.startswith("Merge")
        or commit_message.startswith("fixup!")
        or commit_message.startswith("squash!")
        or not commit_message
    ):
        sys.exit(0)

    # Get staged diff
    try:
        diff_text = subprocess.check_output(
            ["git", "diff", "--cached"], text=True, stderr=subprocess.DEVNULL
        )
    except subprocess.CalledProcessError:
        diff_text = "(could not retrieve staged diff)"

    print(f"\n{CYAN}[commit-grader] Grading your commit message...{RESET}")

    try:
        result = grader.grade(diff_text, commit_message)
    except RuntimeError as e:
        # If Ollama is down, warn but don't block the commit
        print(f"{YELLOW}[commit-grader] Warning: {e}{RESET}")
        print(f"{YELLOW}[commit-grader] Skipping grade — commit proceeding.{RESET}\n")
        sys.exit(0)

    score      = result.get("score", 0)
    grade      = result.get("grade", "?")
    issues     = result.get("issues", [])
    suggestion = result.get("suggestion", "")
    c          = _score_color(score)

    print()
    print(f"  {BOLD}Score     :{RESET}  {c}{BOLD}{score}/10  {grade}{RESET}")
    print(f"  {BOLD}Message   :{RESET}  {DIM}{commit_message}{RESET}")

    if issues:
        print(f"\n  {RED}{BOLD}Issues:{RESET}")
        for issue in issues:
            print(f"    {RED}✗{RESET}  {issue}")

    if suggestion:
        print(f"\n  {GREEN}{BOLD}Suggested:{RESET}")
        print(f"    {GREEN}✓{RESET}  {BOLD}{suggestion}{RESET}")

    print()

    # Save to history regardless of pass/fail
    hist.save(commit_message, result)

    if score < MIN_PASS_SCORE:
        print(f"  {RED}{BOLD}✗  COMMIT BLOCKED — score {score} is below minimum ({MIN_PASS_SCORE}){RESET}")
        print(f"  {DIM}Edit your message and try again, or skip with: git commit --no-verify{RESET}")
        print()
        sys.exit(1)     # non-zero exit blocks the commit

    elif score < WARN_SCORE:
        print(f"  {YELLOW}{BOLD}⚠  WARNING — score is low, consider the suggestion above{RESET}")
        print(f"  {DIM}Proceeding anyway. Skip checks with: git commit --no-verify{RESET}")
    else:
        print(f"  {GREEN}{BOLD}✓  Good commit message — proceeding{RESET}")

    print()
    sys.exit(0)


if __name__ == "__main__":
    main()
