#!/usr/bin/env python3
"""Force-push only over the remote commits recorded before a rewrite, for one branch or a whole stack.

Run in the target repository with Python 3 and Git.

  record BRANCH [BRANCH ...]   Write one branch=oid line per branch to stdout.
  push-branch LEASE_FILE      Force-push the one branch in the file with plain git.
  push-stack LEASE_FILE [PREPARED_FILE]
                              Push all recorded branches to origin in one atomic push. By default use
                              same-named local branches. PREPARED_FILE supplies branch=commit lines
                              for exactly the leased branches when rebases were prepared detached.

For a single branch, record and push-branch both take these options. Pass the
same ones to each:

  --remote NAME_OR_URL        Where the branch is, such as a fork. Default: origin.
  --source COMMIT             What to push. Default: the local branch of the same
                              name. BRANCH is always the branch's name on the remote.

Record before the first edit or rewrite. record stops when the local branch
lacks the remote's commit. Save its output to a private lease file for this run.
An empty OID means the branch must still be absent on the remote.

push-branch passes the recorded commit to Git as an explicit lease. On success
it reads the remote ref back and prints its new branch=oid line, the lease for
the next push. Git's and the hooks' own output goes to stderr.
"""

import os
from pathlib import Path
import re
import subprocess
import sys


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


def push(args, *, stack):
    positions, remote, source = parse_options(args, () if stack else ("--remote", "--source"))
    if len(positions) not in ((1, 2) if stack else (1,)):
        raise ValueError("supply one lease file")
    expected = read_leases(positions[0])
    if not stack and len(expected) != 1:
        raise ValueError("push-branch takes one branch")
    prepared = read_leases(positions[1]) if len(positions) == 2 else None
    if prepared is not None and (prepared.keys() != expected.keys() or not all(prepared.values())):
        raise ValueError("prepared commits must cover exactly the recorded branches")
    updates = {}
    for ref in expected:
        commit = prepared[ref] if prepared is not None else source or ref
        updates[ref] = subprocess.check_output(
            ["git", "rev-parse", "--verify", f"{commit}^{{commit}}"], text=True).strip()
    cmd = ["git", "push"]
    if stack:
        cmd.append("--atomic")
    cmd.extend(f"--force-with-lease={ref}:{oid}" for ref, oid in expected.items())
    cmd.append(remote)
    cmd.extend(f"{new}:{ref}" for ref, new in updates.items())
    # Hooks can write to stdout, which holds only the verified next leases.
    status = subprocess.run(cmd, stdout=sys.stderr).returncode
    if status:
        return status
    actual = remote_tips(remote, updates)
    for ref, new in updates.items():
        if actual.get(ref) != new:
            raise ValueError(f"{remote} does not have {new} at {ref} after the push")
    for ref, new in updates.items():
        print(f"{ref[len('refs/heads/'):]}={new}")
    return 0


def run_guard(args):
    if args[:1] == ["record"]:
        return record(args[1:])
    if args[:1] == ["push-branch"]:
        return push(args[1:], stack=False)
    if args[:1] == ["push-stack"]:
        return push(args[1:], stack=True)
    if args == ["--help"]:
        print(__doc__)
        return 0
    raise ValueError("expected record, push-branch or push-stack; see --help")


if __name__ == "__main__":
    try:
        sys.exit(run_guard(sys.argv[1:]))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"push guard: {error}", file=sys.stderr)
        sys.exit(1)
