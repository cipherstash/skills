#!/usr/bin/env python3
"""Guard stack pushes against the remote branch tips recorded before a rewrite.

Run in the target repository with Python 3, Git and the gh-stack extension.
Set GH_REPO to origin's repository before running a stack operation.

  record BRANCH [BRANCH ...]   Write one branch=oid line per branch to stdout.
  push LEASE_FILE             Run gh stack push against origin.
  submit LEASE_FILE           Run gh stack submit --auto against origin.
  sync LEASE_FILE [--prune]   Run gh stack sync against origin.

Save successful record output to a private lease file for this run. An empty
OID means the branch must still be absent on origin. The pre-push hook checks
every proposed ref before forwarding the original input to the repository's
hook. Other Git hooks run with the original hook configuration as well.

A successful operation exits 0. Invalid input, a missing dependency, or a
rejected pre-push hook exits 1 with a diagnostic. Otherwise the script passes
through the stack command's output and exit status. Check sync output and
published tips as directed in the skill, even when sync exits 0.
"""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


# Git can run these client hooks while gh-stack checks out, rebases, commits,
# fetches and pushes. Resolve each original hook in its invoking worktree: a
# relative core.hooksPath or a conditional include can change across checkouts.
CLIENT_HOOKS = (
    "applypatch-msg", "pre-applypatch", "post-applypatch", "pre-commit",
    "pre-merge-commit", "prepare-commit-msg", "commit-msg", "post-commit",
    "pre-rebase", "post-checkout", "post-merge", "pre-push", "post-rewrite",
    "reference-transaction", "post-index-change", "pre-auto-gc",
)


def git_path(path, env):
    output = subprocess.check_output(
        ["git", "rev-parse", "--path-format=absolute", "--git-path", path], env=env,
    )
    return Path(os.fsdecode(output).rstrip("\n"))


def check_updates(data, expected, remote):
    if remote != "origin":
        raise ValueError(f"unexpected push remote {remote}")
    for line in data.splitlines():
        _, new, ref, old = os.fsdecode(line).split()
        if ref not in expected or not new.strip("0"):
            raise ValueError(f"unexpected ref update: {ref}")
        actual = old if old.strip("0") else ""
        if actual != expected[ref]:
            raise ValueError(f"{ref}: expected {expected[ref] or 'absent'}, remote has {actual or 'absent'}")


def run_hook(name, args):
    directory = Path(sys.argv[0]).parent
    settings = json.loads((directory / "guard.json").read_text())
    original_env = os.environ.copy()
    index = settings["index"]
    original_env.pop(f"GIT_CONFIG_KEY_{index}")
    original_env.pop(f"GIT_CONFIG_VALUE_{index}")
    if settings["count"] is None:
        original_env.pop("GIT_CONFIG_COUNT")
    else:
        original_env["GIT_CONFIG_COUNT"] = settings["count"]
    original = git_path("hooks", original_env) / name
    data = None
    if name == "pre-push":
        data = sys.stdin.buffer.read()
        check_updates(data, settings["expected"], args[0])
    if os.access(original, os.X_OK) and original.is_file():
        return subprocess.run([original, *args], input=data, env=original_env).returncode
    return 0


def record(branches):
    if not branches:
        raise ValueError("supply the stack branch names from bottom to top")
    refs = [f"refs/heads/{branch}" for branch in branches]
    for ref in refs:
        subprocess.run(["git", "check-ref-format", ref], check=True)
    output = subprocess.check_output(["git", "ls-remote", "--refs", "origin", *refs])
    remote = {}
    for line in output.splitlines():
        oid, ref = os.fsdecode(line).split("\t")
        remote[ref] = oid
    leases = []
    for branch, ref in zip(branches, refs):
        oid = remote.get(ref, "")
        if oid and subprocess.run(["git", "merge-base", "--is-ancestor", oid, ref]).returncode:
            raise ValueError(f"{ref} must contain origin's {oid} before recording the first lease")
        leases.append(f"{branch}={oid}")
    print("\n".join(leases))
    return 0


def run_guard(args):
    if args[:1] == ["record"]:
        return record(args[1:])
    if args == ["--help"]:
        print(__doc__)
        return 0
    if len(args) < 2 or args[0] not in ("push", "submit", "sync"):
        raise ValueError("expected record, push, submit or sync; see --help")
    operation, lease_file, *options = args
    if options and (operation != "sync" or options != ["--prune"]):
        raise ValueError("only sync accepts --prune")
    command = ["gh", "stack", operation]
    if operation == "submit":
        command.append("--auto")
    command.extend([*options, "--remote", "origin"])
    leases = Path(lease_file).read_text().splitlines()
    if not leases:
        raise ValueError("the lease file contains no recorded branch tips")
    expected = {}
    for lease in leases:
        branch, separator, oid = lease.rpartition("=")
        ref = f"refs/heads/{branch}"
        if not separator or ref in expected or (oid and not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", oid)):
            raise ValueError(f"invalid or repeated lease: {lease}")
        subprocess.run(["git", "check-ref-format", ref], check=True)
        expected[ref] = oid
    count = os.environ.get("GIT_CONFIG_COUNT")
    index = int(count or 0)
    with tempfile.TemporaryDirectory(prefix="gh-stack-push-") as temporary:
        hooks = Path(temporary).resolve()
        for name in CLIENT_HOOKS:
            (hooks / name).symlink_to(Path(__file__).resolve())
        (hooks / "guard.json").write_text(json.dumps({"count": count, "index": index, "expected": expected}))
        env = os.environ.copy()
        env.update({"GH_STACK_NO_ATOMIC": "", "GIT_CONFIG_COUNT": str(index + 1), f"GIT_CONFIG_KEY_{index}": "core.hooksPath",
                    f"GIT_CONFIG_VALUE_{index}": str(hooks)})
        if not os.access(hooks / "pre-push", os.X_OK) or git_path("hooks", env) != hooks:
            raise ValueError("Git did not select the temporary pre-push hook")
        status = subprocess.run(command, env=env).returncode
        if (hooks / "hook-failed").exists():
            return 1
        return status


if __name__ == "__main__":
    name = Path(sys.argv[0]).name
    try:
        status = run_hook(name, sys.argv[1:]) if name in CLIENT_HOOKS else run_guard(sys.argv[1:])
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"stack push guard: {error}", file=sys.stderr)
        status = 1
    if status and name == "pre-push":
        # Some versions of sync log a rejected push and still exit successfully.
        (Path(sys.argv[0]).parent / "hook-failed").touch()
    sys.exit(status)
