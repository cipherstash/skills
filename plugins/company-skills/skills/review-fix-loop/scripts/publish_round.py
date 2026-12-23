#!/usr/bin/env python3
"""Publish one review-fix-loop round: commit the listed files, check, push, read back.

Requires Git and Python 3.9+. Run it from anywhere; every Git command runs in --worktree.

  publish   Commit and push the round, as below.
  tree      Print the tree id a round's commit would have, without committing or staging.
            Takes --worktree and --file. Record it when review-fix's checks finish, and pass
            it to publish as --passed-tree.

publish, in order, stopping at the first failure:

  1. Stops unless the worktree's HEAD is the audited head, naming both commits.
  2. Stages the listed files by name and makes one signed commit of only those files with
     `git commit -S --only`. Other staged files stay staged and out of the commit.
  3. Checks the new commits' signatures with using-github's signatures.py. Stops on an
     unsigned (N) or bad (B) signature. Other statuses are reported and allowed.
  4. When any --check is named, stops if `git status` shows a changed or untracked path that
     is not ignored, since the checks would see a tree other than the commit's. Then runs each
     --check command in the worktree with `sh -c`, so shell syntax works, and stops on the
     first that fails. When --passed-tree equals the new commit's tree, records the checks as
     accepted and runs none.
  5. Reads the branch tip with `git ls-remote`. When the branch is absent, or the tip is not the
     audited head, pushes nothing.
  6. Pushes with `git push <remote> HEAD:refs/heads/<branch>`, a plain fast-forward push.
  7. Reads the tip back, once more if the read fails, and reports the push when the observed tip equals
     or descends from the local HEAD.

A named --remote is read and pushed through its push URL (`git remote get-url --push`), so
a remote that fetches from one repository and pushes to another is read where it is pushed.

It never force-pushes, rebases or rewrites a commit. Whenever it made commits and did not
verify a push, it creates --recovery-branch at the local HEAD or reports the worktree holding them.

Output: one JSON object on stdout, with these fields:

  result          pushed, wrong-head, nothing-to-commit, commit-failed, signature-failed,
                  unlisted-changes, check-failed, branch-missing, branch-moved, push-refused,
                  unverified, error or usage
  pushed          the commit read back from the remote, only when result is pushed; else null
  head            the worktree's HEAD when the command stopped
  auditedHead     the audited head as given
  observedTip     the remote branch tip last read, or null when not read or the branch is absent
  recoveryBranch  the local branch that keeps the round's commits, or null when none was made
  commits         the new commits, oldest first
  signatures      signatures.py's rows: status, commit, author and subject
  checks          one {command, status, exit} per --check; status is passed, failed or accepted
  error           what stopped the command, or null

Git's, the hooks' and the checks' own output goes to stderr.

Exit status:

  0  pushed: the remote tip contains the new commit.
  1  stopped: any result but pushed, branch-moved or push-refused. Nothing was pushed, or the
     push could not be verified (unverified).
  2  usage: bad arguments, a missing worktree or unreadable message file, or the recovery
     branch already exists.
  3  branch-moved or push-refused: someone else pushed, or the remote refused the push.
     Nothing was pushed. The commits are on the recovery branch for the integration agent.
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


SIGNATURES = Path(__file__).resolve().parents[2] / "using-github" / "scripts" / "signatures.py"
EXIT = {"pushed": 0, "usage": 2, "branch-moved": 3, "push-refused": 3}


class Stop(Exception):
    def __init__(self, result, error):
        super().__init__(error)
        self.result = result
        self.error = error


def git(worktree, *args, stdin=None, check=True):
    result = subprocess.run(["git", *args], cwd=worktree, input=stdin, capture_output=True, text=True)
    if check and result.returncode:
        raise subprocess.CalledProcessError(result.returncode, ["git", *args], result.stdout, result.stderr)
    return result


def rev(worktree, revision):
    result = git(worktree, "rev-parse", "--verify", "--quiet", "--end-of-options", revision, check=False)
    return result.stdout.strip() if result.returncode == 0 else None


def push_url(worktree, remote):
    """The URL `git push` uses for a named remote; a URL or path is returned as given."""
    result = git(worktree, "remote", "get-url", "--push", "--", remote, check=False)
    return result.stdout.strip() if result.returncode == 0 and result.stdout.strip() else remote


def remote_tip(worktree, remote, branch):
    output = git(worktree, "ls-remote", "--", remote, f"refs/heads/{branch}").stdout
    for line in output.splitlines():
        oid, _, ref = line.partition("\t")
        if ref == f"refs/heads/{branch}":
            return oid
    return None


def candidate_tree(worktree, files):
    """The tree of HEAD with the listed files' working copies, built in a throwaway index."""
    with tempfile.TemporaryDirectory() as directory:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(directory) / "index"))
        for args in (["read-tree", "HEAD"], ["add", "--", *files]):
            subprocess.run(["git", *args], cwd=worktree, env=env, check=True, capture_output=True, text=True)
        return subprocess.run(["git", "write-tree"], cwd=worktree, env=env, check=True,
                              capture_output=True, text=True).stdout.strip()


def check_signatures(worktree, audited, out):
    result = subprocess.run([sys.executable, str(SIGNATURES), audited, "HEAD"], cwd=worktree,
                            capture_output=True, text=True)
    for line in result.stdout.splitlines():
        status, commit, rest = (line.split(" ", 2) + ["", ""])[:3]
        out["signatures"].append({"status": status, "commit": commit, "authorAndSubject": rest})
    if result.returncode:
        raise Stop("signature-failed", (result.stderr.strip() or "signatures.py failed"))
    bad = [row["commit"] for row in out["signatures"] if row["status"] == "B"]
    if bad:
        raise Stop("signature-failed", f"bad signature on {', '.join(bad)}")


def changed_paths(worktree):
    """Every changed, staged or untracked path that is not ignored, from `git status -z`."""
    entries = iter(git(worktree, "status", "--porcelain", "-z", "--untracked-files=all").stdout.split("\0"))
    paths = set()
    for entry in entries:
        if len(entry) > 3:
            paths.add(entry[3:])
            if set(entry[:2]) & {"R", "C"}:
                paths.add(next(entries, ""))
    return sorted(path for path in paths if path)


def run_checks(worktree, commands, passed_tree, out):
    if not commands:
        return
    unlisted = changed_paths(worktree)
    if unlisted:
        raise Stop("unlisted-changes", "the checks would see changes the commit leaves out: " + ", ".join(unlisted))
    tree = rev(worktree, "HEAD^{tree}")
    if passed_tree and rev(worktree, f"{passed_tree}^{{tree}}") == tree:
        out["checks"] = [{"command": command, "status": "accepted", "exit": None} for command in commands]
        return
    for command in commands:
        try:
            code = subprocess.run(["sh", "-c", command], cwd=worktree, stdout=sys.stderr).returncode
        except OSError as error:
            out["checks"].append({"command": command, "status": "failed", "exit": None})
            raise Stop("check-failed", f"{command}: {error}")
        out["checks"].append({"command": command, "status": "passed" if code == 0 else "failed", "exit": code})
        if code:
            raise Stop("check-failed", f"{command} exited {code}")


def push_round(args, out):
    worktree, audited = args.worktree, out["auditedHead"]
    out["head"] = rev(worktree, "HEAD")
    resolved = rev(worktree, f"{audited}^{{commit}}")
    if resolved is None or resolved != out["head"]:
        raise Stop("wrong-head", f"worktree HEAD is {out['head']}, not the audited head {audited}")
    audited = resolved

    try:
        git(worktree, "add", "--", *args.file)
    except subprocess.CalledProcessError as error:
        raise Stop("commit-failed", error.stderr.strip())
    if git(worktree, "diff", "--cached", "--quiet", "HEAD", "--", *args.file, check=False).returncode == 0:
        raise Stop("nothing-to-commit", "the listed files do not differ from the audited head")
    commit = git(worktree, "commit", "-S", "--only", "-F", "-", "--", *args.file, stdin=args.message, check=False)
    sys.stderr.write(commit.stdout + commit.stderr)
    out["head"] = rev(worktree, "HEAD")
    if commit.returncode or out["head"] == audited:
        raise Stop("commit-failed", commit.stderr.strip() or "git commit made no commit")
    out["commits"] = git(worktree, "rev-list", "--reverse", f"{audited}..HEAD").stdout.split()

    check_signatures(worktree, audited, out)
    run_checks(worktree, args.check, args.passed_tree, out)

    remote = push_url(worktree, args.remote)
    out["observedTip"] = remote_tip(worktree, remote, args.branch)
    if out["observedTip"] is None:
        raise Stop("branch-missing", f"{args.branch} does not exist on {args.remote}")
    if out["observedTip"] != audited:
        raise Stop("branch-moved", f"{args.branch} is at {out['observedTip']}, not the audited head {audited}")

    pushed = git(worktree, "push", "--", remote, f"HEAD:refs/heads/{args.branch}", check=False)
    sys.stderr.write(pushed.stdout + pushed.stderr)
    for attempt in (1, 2):
        try:
            out["observedTip"] = remote_tip(worktree, remote, args.branch)
            break
        except subprocess.CalledProcessError as error:
            out["observedTip"] = None
            if attempt == 2:
                if pushed.returncode:
                    raise Stop("push-refused", pushed.stderr.strip())
                raise Stop("unverified", f"could not read the branch back: {error.stderr.strip()}")
    tip = out["observedTip"]
    if tip and tip not in (audited, out["head"]):
        if rev(worktree, f"{tip}^{{commit}}") is None:
            fetched = git(worktree, "fetch", "--no-tags", "--no-write-fetch-head", "--", remote, tip, check=False)
            if fetched.returncode:
                raise Stop("unverified", f"could not fetch observed tip {tip}: {fetched.stderr.strip()}")
        contains = git(worktree, "merge-base", "--is-ancestor", out["head"], tip, check=False)
        if contains.returncode > 1:
            raise Stop("unverified", contains.stderr.strip())
        if contains.returncode == 0:
            out["pushed"] = tip
            return "pushed"
    if tip == out["head"]:
        out["pushed"] = tip
        return "pushed"
    if pushed.returncode:
        raise Stop("push-refused", pushed.stderr.strip())
    raise Stop("unverified", f"{args.branch} reads back as {out['observedTip']}, not {out['head']}")


def publish(args):
    out = {"result": None, "pushed": None, "head": None, "auditedHead": args.audited_head, "observedTip": None,
           "recoveryBranch": None, "commits": [], "signatures": [], "checks": [], "error": None}
    worktree = args.worktree
    if args.message_error:
        out.update(result="usage", error=args.message_error)
        return out
    if not Path(worktree).is_dir():
        out.update(result="usage", error=f"worktree {worktree} is not a directory")
        return out
    try:
        problems = preflight(args)
    except (OSError, subprocess.CalledProcessError) as error:
        out.update(result="error", error=(getattr(error, "stderr", None) or str(error)).strip())
        return out
    if problems:
        out.update(result="usage", error="; ".join(problems))
        return out
    try:
        out["result"] = push_round(args, out)
    except Stop as stop:
        out.update(result=stop.result, error=stop.error)
    except (OSError, subprocess.CalledProcessError) as error:
        out.update(result="error", error=(getattr(error, "stderr", None) or str(error)).strip())
    if out["result"] != "pushed" and out["commits"]:
        kept = git(worktree, "branch", "--", args.recovery_branch, "HEAD", check=False)
        if kept.returncode == 0:
            out["recoveryBranch"] = args.recovery_branch
        else:
            out["result"] = "error"
            out["error"] = f"{out['error']}; commits remain in {Path(worktree).resolve()}; could not create {args.recovery_branch}: {kept.stderr.strip()}"
    return out


def preflight(args):
    worktree = args.worktree
    problems = []
    if git(worktree, "check-ref-format", "--branch", args.recovery_branch, check=False).returncode:
        problems.append(f"bad recovery branch name {args.recovery_branch!r}")
    elif rev(worktree, f"refs/heads/{args.recovery_branch}"):
        problems.append(f"recovery branch {args.recovery_branch} already exists")
    if git(worktree, "check-ref-format", f"refs/heads/{args.branch}", check=False).returncode:
        problems.append(f"bad branch name {args.branch!r}")
    if not args.message.strip():
        problems.append("the commit message is empty")
    return problems


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        print(json.dumps({"result": "usage", "error": message}))
        self.exit(2)


def main(argv=None):
    parser = ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    tree = commands.add_parser("tree", help="print the tree id the round's commit would have")
    tree.add_argument("--worktree", default=".")
    tree.add_argument("--file", action="append", required=True)
    run = commands.add_parser("publish", help="commit, check, push and read back the round",
                              description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    run.add_argument("--worktree", default=".", help="the round's worktree, detached at the audited head")
    run.add_argument("--audited-head", required=True, help="the commit the round's audit read")
    run.add_argument("--remote", required=True, help="remote name or URL of the head repository, a fork's for a fork")
    run.add_argument("--branch", required=True, help="the pull request's head branch on that remote")
    run.add_argument("--file", action="append", required=True, help="a file to commit; repeat for each")
    message = run.add_mutually_exclusive_group(required=True)
    message.add_argument("--message", help="the commit message")
    message.add_argument("--message-file", type=Path, help="a file holding the commit message")
    run.add_argument("--recovery-branch", required=True, help="local branch that keeps unpushed commits")
    run.add_argument("--check", action="append", default=[], help="a pre-push check command; repeat for each")
    run.add_argument("--passed-tree", help="tree id the caller's checks passed on; skips them for that tree")
    args = parser.parse_args(argv)

    if args.command == "tree":
        try:
            print(candidate_tree(args.worktree, args.file))
        except (OSError, subprocess.CalledProcessError) as error:
            print((getattr(error, "stderr", None) or str(error)).strip(), file=sys.stderr)
            return 1
        return 0

    args.message_error = None
    if args.message_file is not None:
        try:
            args.message = args.message_file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            args.message, args.message_error = "", f"cannot read --message-file {args.message_file}: {error}"
    out = publish(args)
    print(json.dumps(out, indent=2))
    return EXIT.get(out["result"], 1)


if __name__ == "__main__":
    sys.exit(main())
