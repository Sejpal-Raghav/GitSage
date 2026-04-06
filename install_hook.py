#!/usr/bin/env python3
"""
install_hook.py
---------------
Installs commit-grader as a git commit-msg hook in a target repo.

Usage:
  # Install in the current repo
  python install_hook.py

  # Install in a specific repo
  python install_hook.py --repo /path/to/your/repo

  # Uninstall
  python install_hook.py --uninstall
"""

import argparse
import os
import shutil
import stat
import sys


HOOK_NAME    = "commit-msg"
HOOK_SCRIPT  = os.path.abspath("hook.py")
GRADER_DIR   = os.path.dirname(HOOK_SCRIPT)


RESET  = "\033[0m"
BOLD   = "\033[1m"
RED    = "\033[91m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"


def find_git_root(path: str) -> str | None:
    """Walks up the directory tree to find the .git folder."""
    current = os.path.abspath(path)
    while True:
        if os.path.isdir(os.path.join(current, ".git")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return None
        current = parent


def install(repo_path: str) -> None:
    git_root = find_git_root(repo_path)
    if not git_root:
        print(f"{RED}Error: No git repository found at {repo_path}{RESET}")
        sys.exit(1)

    hooks_dir = os.path.join(git_root, ".git", "hooks")
    os.makedirs(hooks_dir, exist_ok=True)

    hook_path = os.path.join(hooks_dir, HOOK_NAME)

    # Backup existing hook if there is one
    if os.path.exists(hook_path):
        backup = hook_path + ".backup"
        shutil.copy2(hook_path, backup)
        print(f"{YELLOW}Existing hook backed up to: {backup}{RESET}")

    # Write a small shell wrapper that calls our hook.py
    # This way the Python path is always correct regardless of where git runs from
    wrapper = f"""#!/bin/sh
# commit-grader hook — installed by install_hook.py
exec python3 "{HOOK_SCRIPT}" "$@"
"""

    with open(hook_path, "w") as f:
        f.write(wrapper)

    # Make it executable
    st = os.stat(hook_path)
    os.chmod(hook_path, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)

    print(f"{GREEN}{BOLD}✓  Hook installed:{RESET}  {hook_path}")
    print(f"   commit-grader will now run on every commit in:")
    print(f"   {git_root}")
    print()
    print(f"   To bypass for a single commit:  {BOLD}git commit --no-verify{RESET}")
    print(f"   To uninstall:                   {BOLD}python install_hook.py --uninstall{RESET}")


def uninstall(repo_path: str) -> None:
    git_root = find_git_root(repo_path)
    if not git_root:
        print(f"{RED}Error: No git repository found at {repo_path}{RESET}")
        sys.exit(1)

    hook_path = os.path.join(git_root, ".git", "hooks", HOOK_NAME)

    if not os.path.exists(hook_path):
        print(f"{YELLOW}No hook found at {hook_path}{RESET}")
        return

    # Only remove if it's our hook
    with open(hook_path, "r") as f:
        content = f.read()

    if "commit-grader" not in content:
        print(f"{YELLOW}Hook at {hook_path} was not installed by commit-grader. Skipping.{RESET}")
        return

    os.remove(hook_path)

    # Restore backup if one exists
    backup = hook_path + ".backup"
    if os.path.exists(backup):
        shutil.move(backup, hook_path)
        print(f"{GREEN}✓  Previous hook restored from backup.{RESET}")
    else:
        print(f"{GREEN}✓  Hook removed: {hook_path}{RESET}")


def main():
    parser = argparse.ArgumentParser(
        description="Install or uninstall the commit-grader git hook."
    )
    parser.add_argument(
        "--repo",
        type=str,
        default=os.getcwd(),
        help="Path to the target git repository (default: current directory)",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="Remove the hook",
    )

    args = parser.parse_args()

    if args.uninstall:
        uninstall(args.repo)
    else:
        install(args.repo)


if __name__ == "__main__":
    main()
