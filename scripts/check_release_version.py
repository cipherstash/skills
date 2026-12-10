#!/usr/bin/env python3
"""Release version check: only the Release PR changes the version (ADR 0022).

Usage: check_release_version.py <base branch> <head branch>

Run from a checkout of a pull request. When the base is `main`, every plugin manifest must hold the same version as
`main` where the pull request branched from it, unless the head branch is release-please's, whose name starts with
`release-please--`. For any other base, such as the feature branch or ticket branch a stacked pull request targets, it
passes without checking. That the three manifests hold one version is validate.py's check.

The base is read from `origin/<base>` when that ref exists, as in CI after fetching the base, and from the local
branch otherwise. Comparing with the merge base, not the tip of `main`, means a release merged into `main` after the
branch started is not counted as this branch's change. In CI, which checks out the pull request merged into its base,
the two are the same. Exit status: 0 when the check passes, 1 when it fails, 2 on a usage or git error.
"""

import json
import subprocess
import sys

from validate import MANIFESTS


CHECKED_BASE = "main"
RELEASE_BRANCH_PREFIX = "release-please--"


class CheckError(Exception):
    """A problem that stops the check before it can decide, such as a git error or a missing manifest."""


def git(*args):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if result.returncode != 0:
        raise CheckError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def base_ref(base):
    remote = f"refs/remotes/origin/{base}"
    found = subprocess.run(["git", "rev-parse", "--verify", "--quiet", remote], capture_output=True)
    return f"origin/{base}" if found.returncode == 0 else base


def version_at(ref, path):
    """Return the version in the manifest at path, as committed at ref."""
    try:
        version = json.loads(git("show", f"{ref}:{path}"))["version"]
    except (ValueError, KeyError, TypeError) as error:
        raise CheckError(f"cannot read the version in {path} at {ref}: {error}") from error
    if not isinstance(version, str):
        raise CheckError(f"the version in {path} at {ref} is not a string")
    return version


def check(base, head):
    """Return the problems that fail the check, or an empty list when it passes."""
    if base != CHECKED_BASE:
        print(f"Release version: not checked, because the base is {base}, not {CHECKED_BASE}.")
        return []
    if head.startswith(RELEASE_BRANCH_PREFIX):
        print(f"Release version: not checked, because {head} is release-please's Release PR branch.")
        return []
    start = git("merge-base", base_ref(base), "HEAD").strip()
    problems = []
    for path in MANIFESTS:
        before = version_at(start, path)
        after = version_at("HEAD", path)
        if after != before:
            problems.append(f"{path} is at {after}, not {CHECKED_BASE}'s {before}")
    if problems:
        problems.insert(
            0,
            "Only the Release PR changes the version, and release-please opens it. Put the version in these "
            f"manifests back to {CHECKED_BASE}'s:",
        )
    else:
        print(f"Release version: unchanged from {CHECKED_BASE}'s.")
    return problems


def main(argv):
    if len(argv) != 2 or not all(argv):
        print("usage: check_release_version.py <base branch> <head branch>", file=sys.stderr)
        return 2
    try:
        problems = check(*argv)
    except CheckError as error:
        print(f"Release version: {error}", file=sys.stderr)
        return 1
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
