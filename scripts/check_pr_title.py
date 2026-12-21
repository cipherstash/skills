#!/usr/bin/env python3
"""Pull request title check (ADR 0022).

Usage: TITLE=<pull request title> check_pr_title.py

Pull requests into `main` merge by squash, with the pull request title as the commit title, and release-please builds
the version and the changelog from those commit titles. So the title must be a Conventional Commits header:
`<type>[(scope)][!]: <description>`, where the type is one of TYPES.

The title comes from the environment, not an argument, so CI never puts it in a shell command. Exit status: 0 when
the title passes, 1 when it fails, 2 when TITLE is not set.
"""

import os
import re
import sys


TYPES = ("feat", "fix", "docs", "chore", "refactor", "test", "ci", "build", "perf", "revert")
HEADER = re.compile(rf"(?:{'|'.join(TYPES)})(?:\([^()\s][^()\r\n]*\))?!?: \S.*")


def check(title):
    """Return the problem that fails the check, or None when the title passes."""
    if HEADER.fullmatch(title):
        return None
    return (
        f"The pull request title {title!r} does not follow Conventional Commits. Write it as "
        f"`<type>(<scope>): <description>`, where the scope and a `!` before the colon are optional, and the type "
        f"is one of: {', '.join(TYPES)}. For example: `feat(implement-tickets): resume from the progress file`."
    )


def main():
    title = os.environ.get("TITLE")
    if title is None:
        print("usage: TITLE=<pull request title> check_pr_title.py", file=sys.stderr)
        return 2
    problem = check(title)
    if problem:
        print(problem)
        return 1
    print(f"Pull request title: {title!r} follows Conventional Commits.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
