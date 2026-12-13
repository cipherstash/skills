#!/usr/bin/env python3
"""Force-push only over the remote commits recorded before a rewrite, for one branch or a whole stack.

Run in the target repository with Python 3 and Git. push, submit and sync also
need the gh-stack extension, and GH_REPO set to origin's repository.

  record BRANCH [BRANCH ...]   Write one branch=oid line per branch to stdout.
  push-branch LEASE_FILE      Force-push the one branch in the file with plain git.
  push LEASE_FILE             Run gh stack push against origin.
  submit LEASE_FILE           Run gh stack submit --auto against origin.
  sync LEASE_FILE [--prune]   Run gh stack sync against origin.

For a single branch, record and push-branch both take these options. Pass the
same ones to each:

  --remote NAME_OR_URL        Where the branch is, such as a fork. Default: origin.
  --source COMMIT             What to push. Default: the local branch of the same
                              name. BRANCH is always the branch's name on the remote.

Record before the first edit or rewrite. record stops when the local branch
lacks the remote's commit. Save its output to a private lease file for this run.
An empty OID means the branch must still be absent on the remote.

push-branch passes the recorded commit to Git as an explicit lease. The stack
operations use a pre-push hook that checks every proposed ref before forwarding
the original input to the repository's hook. Other Git hooks run with the
original hook configuration as well.

A successful operation exits 0. push-branch then reads the branch back and
prints its new branch=oid line, the lease for the next push, and nothing else on
stdout: Git's and the hooks' own output goes to stderr. Invalid input, a
missing dependency, or a refused push exits 1 with a diagnostic. Otherwise the
script passes through the command's output and exit status. Check sync output and
published tips as stacking-pull-requests directs, even when sync exits 0.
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


def parse_options(args, allowed):
    """Split arguments into positions and the options in allowed, each of which takes a value."""
    positions, options = [], {}
    rest = iter(args)
    for arg in rest:
        if arg in allowed:
            options[arg] = next(rest, None)
            if not options[arg] or options[arg].startswith("-"):
                raise ValueError(f"{arg} needs a value")
        elif arg.startswith("-"):
            raise ValueError(f"unexpected option {arg}")
        else:
            positions.append(arg)
    return positions, options.get("--remote", "origin"), options.get("--source")


def remote_tips(remote, refs):
    output = subprocess.check_output(["git", "ls-remote", "--refs", remote, *refs])
    return {ref: oid for oid, ref in (os.fsdecode(line).split("\t") for line in output.splitlines())}


def record(args):
    branches, remote, source = parse_options(args, ("--remote", "--source"))
    if not branches:
        raise ValueError("supply the branch names, a stack's from bottom to top")
    if source and len(branches) != 1:
        raise ValueError("--source goes with one branch")
    refs = [f"refs/heads/{branch}" for branch in branches]
    for ref in refs:
        subprocess.run(["git", "check-ref-format", ref], check=True)
    tips = remote_tips(remote, refs)
    leases = []
    for branch, ref in zip(branches, refs):
        oid = tips.get(ref, "")
        if oid and subprocess.run(["git", "merge-base", "--is-ancestor", oid, source or ref]).returncode:
            raise ValueError(f"{source or ref} must contain {remote}'s {oid} before recording the first lease")
        leases.append(f"{branch}={oid}")
    print("\n".join(leases))
    return 0


def read_leases(lease_file):
    """The recorded commit of each remote ref, or an empty string where the ref must be absent."""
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
    return expected


def push_branch(args):
    positions, remote, source = parse_options(args, ("--remote", "--source"))
    if len(positions) != 1:
        raise ValueError("push-branch takes one lease file")
    expected = read_leases(positions[0])
    if len(expected) != 1:
        raise ValueError("push-branch takes one branch; use push for a stack")
    (ref, oid), = expected.items()
    new = subprocess.check_output(
        ["git", "rev-parse", "--verify", f"{source or ref}^{{commit}}"], text=True).strip()
    # A pre-push hook can print to stdout, which holds only the next lease.
    status = subprocess.run(["git", "push", f"--force-with-lease={ref}:{oid}", remote, f"{new}:{ref}"],
                            stdout=sys.stderr).returncode
    if status:
        return status
    if remote_tips(remote, [ref]).get(ref) != new:
        raise ValueError(f"{remote} does not have {new} at {ref} after the push")
    print(f"{ref[len('refs/heads/'):]}={new}")
    return 0


def run_guard(args):
    if args[:1] == ["record"]:
        return record(args[1:])
    if args[:1] == ["push-branch"]:
        return push_branch(args[1:])
    if args == ["--help"]:
        print(__doc__)
        return 0
    if len(args) < 2 or args[0] not in ("push", "submit", "sync"):
        raise ValueError("expected record, push-branch, push, submit or sync; see --help")
    operation, lease_file, *options = args
    if options and (operation != "sync" or options != ["--prune"]):
        raise ValueError("only sync accepts --prune")
    command = ["gh", "stack", operation]
    if operation == "submit":
        command.append("--auto")
    command.extend([*options, "--remote", "origin"])
    expected = read_leases(lease_file)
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
        print(f"push guard: {error}", file=sys.stderr)
        status = 1
    if status and name == "pre-push":
        # Some versions of sync log a rejected push and still exit successfully.
        (Path(sys.argv[0]).parent / "hook-failed").touch()
    sys.exit(status)
