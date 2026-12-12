#!/usr/bin/env python3
"""Look up a repo's pull requests through an authenticated `gh`, reading every page. Read-only.

Usage:
  prs.py open --repo OWNER/REPO --package NAME --default BRANCH
  prs.py history --repo OWNER/REPO --branch NAME

Standard library plus the gh CLI (2.48 or later). Python 3.9+. REST only, for hosts that refuse GraphQL.

open     prints {open, candidates}. `open` is the number of every open PR. `candidates` are the open PRs into
         --default whose title or head branch names the package, each {number, title, head, user, url}. The
         package is matched as a whole name, ignoring case, as written, without its leading @, or as the slug
         this skill's branches use. A match proves nothing about the lockfiles: measure each candidate.
history  prints every PR, open or closed, whose head is --branch in this repo, as the list of
         {number, state, merged_at} that workspace.py --pr-json reads.

Exit codes: 0 when every page was read, 2 on bad usage or a failed lookup. On exit 2 nothing goes to stdout, so
an incomplete list is never mistaken for a full one.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys


class LookupFailed(Exception):
    pass


def pulls(repo: str, **query: str) -> list[dict]:
    """Every PR the query matches. gh prints the pages it read before it fails, so its output counts only on exit 0."""
    cmd = ["gh", "api", "--method", "GET", f"repos/{repo}/pulls", "--paginate", "--slurp", "-F", "per_page=100"]
    for key, value in query.items():
        cmd += ["-f", f"{key}={value}"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True)
    except OSError as exc:
        raise LookupFailed(f"cannot run gh: {exc}") from exc
    if proc.returncode != 0:
        raise LookupFailed(proc.stderr.strip() or f"gh exited {proc.returncode}")
    try:
        return [pr for page in json.loads(proc.stdout) for pr in page]
    except (ValueError, TypeError) as exc:
        raise LookupFailed(f"gh did not return pages of PRs: {exc}") from exc


def names_package(text: str, package: str) -> bool:
    bare = package.lstrip("@")
    names = "|".join(re.escape(n) for n in (package, bare, bare.replace("/", "-")))
    return re.search(rf"(?<![a-z0-9])(?:{names})(?![a-z0-9])", text, re.I) is not None


def open_prs(repo: str, package: str, default: str) -> dict:
    prs = pulls(repo, state="open")
    return {"open": [pr["number"] for pr in prs],
            "candidates": [{"number": pr["number"], "title": pr["title"], "head": pr["head"]["ref"],
                            "user": (pr["user"] or {}).get("login"), "url": pr["html_url"]}
                           for pr in prs if pr["base"]["ref"] == default
                           and (names_package(pr["title"], package) or names_package(pr["head"]["ref"], package))]}


def history(repo: str, branch: str) -> list[dict]:
    prs = pulls(repo, state="all", head=f"{repo.split('/')[0]}:{branch}")
    return [{key: pr[key] for key in ("number", "state", "merged_at")} for pr in prs]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name, options in (("open", ("--package", "--default")), ("history", ("--branch",))):
        command = sub.add_parser(name)
        for option in ("--repo", *options):
            command.add_argument(option, required=True)
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo):
        parser.error(f"--repo {args.repo!r} must be OWNER/REPO")
    try:
        result = (open_prs(args.repo, args.package, args.default) if args.command == "open"
                  else history(args.repo, args.branch))
    except LookupFailed as exc:
        print(f"error: {args.command} PR lookup for {args.repo} failed: {exc}", file=sys.stderr)
        return 2
    json.dump(result, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
