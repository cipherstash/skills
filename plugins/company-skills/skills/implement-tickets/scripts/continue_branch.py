"""Continue an existing origin branch in the build's assigned clean worktree.

Usage: python3 continue_branch.py <base> <branch>. Requires git and access to
origin. Fetches both tips, checks out the branch and fast-forwards it to the
fetched commit. Prints that commit on success. Exits nonzero on a Git error,
dirty checkout, unpublished local commits or a branch held in another worktree.
"""

import argparse
import subprocess
import sys


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


def resume(base: str, branch: str) -> str:
    names = dict.fromkeys([base, branch])
    for name in names:
        if git("check-ref-format", "--branch", name) != name:
            raise ValueError(f"Expected a literal branch name: {name}")
    if git("status", "--porcelain"):
        raise ValueError("The worktree has uncommitted changes.")
    refs = [f"+refs/heads/{name}:refs/remotes/origin/{name}" for name in names]
    git("fetch", "--atomic", "origin", *refs)
    remote_tip = git("rev-parse", "--verify", f"refs/remotes/origin/{branch}^{{commit}}")
    local = git("for-each-ref", "--format=%(refname)", f"refs/heads/{branch}")
    if f"refs/heads/{branch}" in local.splitlines():
        local_tip = git("rev-parse", "--verify", f"refs/heads/{branch}^{{commit}}")
        status = subprocess.run(["git", "merge-base", "--is-ancestor", local_tip, remote_tip])
        if status.returncode:
            raise ValueError(f"Cannot fast-forward {branch} from {local_tip} to {remote_tip}.")
        git("switch", "--no-overwrite-ignore", "--", branch)
        git("merge", "--ff-only", "--no-overwrite-ignore", remote_tip)
    else:
        git("switch", "--no-overwrite-ignore", "-c", branch, remote_tip)
    head = git("rev-parse", "HEAD")
    if head != remote_tip:
        raise ValueError(f"{branch} moved during checkout: expected {remote_tip}, found {head}.")
    return head


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("branch")
    args = parser.parse_args()
    try:
        print(resume(args.base, args.branch))
    except (subprocess.CalledProcessError, OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
