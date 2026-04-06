#!/usr/bin/env python3
"""
cli.py — commit-grader command line interface

Modes:
  python cli.py --last-commit                          # auto-grade last commit
  git diff HEAD~1 | python cli.py -m "fix bug"         # piped diff
  python cli.py --diff file.diff -m "fix bug"          # diff file
  python cli.py --history                              # show grading history
  python cli.py --history --clear                      # clear history
"""

import argparse
import subprocess
import sys

import grader
import history as hist
from config import MIN_PASS_SCORE, WARN_SCORE


# ── ANSI ───────────────────────────────────────────────────────────────────────
RESET  = "\033[0m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
RED    = "\033[91m"
YELLOW = "\033[93m"
GREEN  = "\033[92m"
CYAN   = "\033[96m"
BLUE   = "\033[94m"


# ── Helpers ────────────────────────────────────────────────────────────────────

def _score_color(score: int) -> str:
    if score >= 8: return GREEN
    if score >= 5: return YELLOW
    return RED

def _fmt_score(score: int) -> str:
    c = _score_color(score)
    return f"{c}{BOLD}{score}/10{RESET}"

def _fmt_grade(grade: str) -> str:
    colors = {"A": GREEN, "B": CYAN, "C": YELLOW, "D": YELLOW, "F": RED}
    c = colors.get(grade, RESET)
    return f"{c}{BOLD}{grade}{RESET}"

def _wrap(text: str, width: int = 64, indent: str = "    ") -> str:
    """Wraps text at word boundaries."""
    words  = text.split()
    lines  = []
    line   = indent
    for word in words:
        if len(line) + len(word) + 1 > width:
            lines.append(line.rstrip())
            line = indent + word + " "
        else:
            line += word + " "
    if line.strip():
        lines.append(line.rstrip())
    return "\n".join(lines)


# ── Output ─────────────────────────────────────────────────────────────────────

def print_result(result: dict, original_message: str) -> None:
    score       = result.get("score", 0)
    grade       = result.get("grade", "?")
    issues      = result.get("issues", [])
    suggestion  = result.get("suggestion", "")
    explanation = result.get("explanation", "")
    criteria    = result.get("criteria", {})

    bar_width = 20
    def bar(val):
        filled = round((val / 10) * bar_width)
        c = _score_color(val)
        return f"{c}{'█' * filled}{DIM}{'░' * (bar_width - filled)}{RESET}"

    print()
    print(f"{BOLD}{'─' * 56}{RESET}")
    print(f"  {CYAN}{BOLD}commit-grader results{RESET}")
    print(f"{'─' * 56}")
    print()
    print(f"  {BOLD}Message  :{RESET}  {DIM}{original_message}{RESET}")
    print(f"  {BOLD}Score    :{RESET}  {_fmt_score(score)}   Grade: {_fmt_grade(grade)}")
    print()

    # Per-criterion breakdown
    if criteria:
        print(f"  {BOLD}Breakdown:{RESET}")
        labels = {
            "clarity":      "Clarity      ",
            "specificity":  "Specificity  ",
            "conventional": "Conventional ",
            "scope":        "Scope        ",
            "length":       "Length       ",
        }
        for key, label in labels.items():
            val = criteria.get(key, 0)
            print(f"    {DIM}{label}{RESET}  {bar(val)}  {_score_color(val)}{val}/10{RESET}")
        print()

    # Issues
    if issues:
        print(f"  {BOLD}{RED}Issues:{RESET}")
        for issue in issues:
            print(f"    {RED}✗{RESET}  {issue}")
        print()

    # Suggestion
    print(f"  {BOLD}{GREEN}Suggested:{RESET}")
    print(f"    {GREEN}✓{RESET}  {BOLD}{suggestion}{RESET}")
    print()

    # Explanation
    if explanation:
        print(f"  {BOLD}Why:{RESET}")
        print(_wrap(explanation))
        print()

    # Pass / warn / fail banner
    if score < MIN_PASS_SCORE:
        print(f"  {RED}{BOLD}✗  BLOCKED  — score {score} is below minimum ({MIN_PASS_SCORE}){RESET}")
    elif score < WARN_SCORE:
        print(f"  {YELLOW}{BOLD}⚠  WARNING  — consider using the suggested message{RESET}")
    else:
        print(f"  {GREEN}{BOLD}✓  PASSED{RESET}")

    print()
    print(f"{BOLD}{'─' * 56}{RESET}")
    print()


# ── Git helpers ────────────────────────────────────────────────────────────────

def _git(*args) -> str:
    try:
        return subprocess.check_output(["git", *args], text=True, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        return ""

def get_last_commit() -> tuple[str, str]:
    """Returns (diff, message) for the most recent commit."""
    diff    = _git("diff", "HEAD~1", "HEAD")
    message = _git("log", "-1", "--pretty=%s").strip()
    if not message:
        print(f"{RED}Error: no commits found or not inside a git repo.{RESET}")
        sys.exit(1)
    return diff, message

def get_staged_diff() -> str:
    """Returns the currently staged diff (for hook mode)."""
    return _git("diff", "--cached")


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="commit-grader",
        description="Grade a git commit message against its diff using a local LLM.",
        formatter_class=argparse.RawTextHelpFormatter,
    )

    parser.add_argument(
        "--message", "-m",
        type=str,
        help="The commit message to grade",
    )
    parser.add_argument(
        "--diff", "-d",
        type=str,
        help="Path to a .diff file",
    )
    parser.add_argument(
        "--last-commit",
        action="store_true",
        help="Auto-grade the last commit in the current repo",
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help="Show grading history",
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="Clear grading history (use with --history)",
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="Don't save this result to history",
    )
    parser.add_argument(
        "--n",
        type=int,
        default=10,
        help="Number of history entries to show (default: 10)",
    )

    args = parser.parse_args()

    # ── History mode ──────────────────────────────────────────────────────────
    if args.history:
        if args.clear:
            hist.clear_history()
        else:
            hist.print_history(n=args.n)
        return

    # ── Grading modes ─────────────────────────────────────────────────────────
    diff_text      = None
    commit_message = None

    if args.last_commit:
        print(f"{CYAN}Fetching last commit...{RESET}")
        diff_text, commit_message = get_last_commit()

    elif args.diff and args.message:
        with open(args.diff, "r") as f:
            diff_text = f.read()
        commit_message = args.message

    elif not sys.stdin.isatty() and args.message:
        diff_text      = sys.stdin.read()
        commit_message = args.message

    else:
        parser.print_help()
        print(f"\n{YELLOW}Examples:{RESET}")
        print("  python cli.py --last-commit")
        print("  git diff HEAD~1 | python cli.py -m 'fix login bug'")
        print("  python cli.py --diff changes.diff -m 'refactor auth'")
        print("  python cli.py --history")
        sys.exit(0)

    if not diff_text or not diff_text.strip():
        print(f"{YELLOW}Warning: diff is empty. Grading message only.{RESET}")
        diff_text = "(no diff provided)"

    print(f"{CYAN}Grading...{RESET}")

    try:
        result = grader.grade(diff_text, commit_message)
    except RuntimeError as e:
        print(f"{RED}Error: {e}{RESET}")
        sys.exit(1)

    print_result(result, commit_message)

    if not args.no_save:
        hist.save(commit_message, result)


if __name__ == "__main__":
    main()
