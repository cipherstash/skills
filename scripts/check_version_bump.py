#!/usr/bin/env python3
"""Version bump content check (ADR 0012).

Usage: check_version_bump.py <base branch>

Run from a checkout of a pull request. When the base is `main` and the pull request changes anything under
plugins/company-skills/, tests included, every plugin manifest must be at a higher version than `main`'s. For any
other base, such as a language's integration branch, it passes without checking. There is no opt-out.

The base is read from `origin/<base>` when that ref exists, as in CI after fetching the base, and from the local
branch otherwise. Exit status: 0 when the check passes, 1 when it fails, 2 on a usage or git error.
"""

import json
import re
import subprocess
import sys


CHECKED_BASE = "main"
PLUGIN = "plugins/company-skills"
MANIFESTS = (
    f"{PLUGIN}/plugin.json",
    f"{PLUGIN}/.codex-plugin/plugin.json",
    f"{PLUGIN}/.claude-plugin/plugin.json",
)
# The grammar from semver.org's specification, version 2.0.0.
NUMBER = r"(?:0|[1-9]\d*)"
IDENTIFIER = r"(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
SEMVER = re.compile(
    rf"({NUMBER})\.({NUMBER})\.({NUMBER})"
    rf"(?:-({IDENTIFIER}(?:\.{IDENTIFIER})*))?"
    r"(?:\+[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*)?"
)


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
    """Return the version string in the manifest at path, as committed at ref."""
    try:
        version = json.loads(git("show", f"{ref}:{path}"))["version"]
    except (ValueError, KeyError, TypeError) as error:
        raise CheckError(f"cannot read the version in {path} at {ref}: {error}") from error
    if not isinstance(version, str):
        raise CheckError(f"the version in {path} at {ref} is not a string")
    return version


def parse(version):
    """Return a sort key for a semantic version, by semver 2.0.0 precedence, or None when it is not one.

    Build metadata is ignored. A pre-release comes before its release, and pre-release identifiers compare one at a
    time: numbers numerically and below words, words in ASCII order, and a shorter list first when the rest match.
    """
    match = SEMVER.fullmatch(version)
    if match is None:
        return None
    major, minor, patch, pre = match.groups()
    identifiers = pre.split(".") if pre else []
    pre_key = tuple((0, int(part), "") if part.isdigit() else (1, 0, part) for part in identifiers)
    return (int(major), int(minor), int(patch), 0 if identifiers else 1, pre_key)


def check(base):
    """Return the problems that fail the check, or an empty list when it passes."""
    if base != CHECKED_BASE:
        print(f"Version bump: not checked, because the base is {base}, not {CHECKED_BASE}.")
        return []
    ref = base_ref(base)
    changed = git("diff", "--name-only", f"{ref}...HEAD", "--", PLUGIN).split()
    if not changed:
        print(f"Version bump: not needed, because nothing under {PLUGIN}/ changed.")
        return []

    base_versions = {version_at(ref, path) for path in MANIFESTS}
    base_keys = {version: parse(version) for version in base_versions}
    if None in base_keys.values() or len(base_versions) != 1:
        raise CheckError(f"{CHECKED_BASE}'s manifests do not hold one semantic version: {sorted(base_versions)}")
    (main_version,) = base_versions
    main_key = base_keys[main_version]

    problems = []
    for path in MANIFESTS:
        version = version_at("HEAD", path)
        key = parse(version)
        if key is None:
            problems.append(f"{path} is at {version}, which is not a semantic version")
        elif not key > main_key:
            problems.append(f"{path} is at {version}, not above {main_version}")
    if problems:
        problems.insert(
            0,
            f"This pull request changes {PLUGIN}/ but does not raise the version. {CHECKED_BASE}'s version is "
            f"{main_version}. Raise version in all three manifests above it:",
        )
    else:
        print(f"Version bump: {CHECKED_BASE}'s version is {main_version}, and every manifest is above it.")
    return problems


def main(argv):
    if len(argv) != 1 or not argv[0]:
        print("usage: check_version_bump.py <base branch>", file=sys.stderr)
        return 2
    try:
        problems = check(argv[0])
    except CheckError as error:
        print(f"Version bump: {error}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
