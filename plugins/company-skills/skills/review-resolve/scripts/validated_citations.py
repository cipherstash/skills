#!/usr/bin/env python3
"""Run inside the audited Git repository with git on PATH and a 7–64 digit hex commit SHA.

Read one repository-relative path:line candidate per stdin line. Print up to eight distinct
locations present in tracked regular text files at that commit, one per line. Silently skip
malformed and out-of-range locations, symlinks, binary files and untracked files.
Exit 1 on bad usage, an invalid commit or a Git error, with a diagnostic on stderr.
"""

import re
import subprocess
import sys


def git(*args):
    return subprocess.run(
        ["git", "--no-replace-objects", "--literal-pathspecs", *args],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
    ).stdout


def validated_citations(commit, candidates):
    if not re.fullmatch(r"[a-fA-F0-9]{7,64}", commit):
        raise ValueError("expected a commit SHA")
    head = git("rev-parse", "--verify", commit + "^{commit}").decode("ascii").strip()
    line_counts = {}
    seen = set()
    for candidate in candidates:
        citation = candidate.rstrip("\r\n")
        match = re.fullmatch(r"([A-Za-z0-9_@.\[\]/-]{1,240}):([1-9][0-9]{0,8})", citation)
        if not match or citation in seen:
            continue
        path, line = match.groups()
        if any(part in ("", ".", "..") for part in path.split("/")):
            continue
        if path not in line_counts:
            entry = git("ls-tree", "--full-tree", "-z", head, "--", path)
            # Only ordinary tracked files, including executables. Symlinks are blobs too.
            line_counts[path] = 0
            if entry.startswith((b"100644 blob ", b"100755 blob ")):
                blob = git("cat-file", "blob", head + ":" + path)
                if b"\0" not in blob:
                    line_counts[path] = blob.count(b"\n") + int(bool(blob) and not blob.endswith(b"\n"))
        if int(line) <= line_counts[path]:
            seen.add(citation)
            yield citation
            if len(seen) == 8:
                return


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: validated_citations.py COMMIT < candidates.txt")
    try:
        citations = list(validated_citations(sys.argv[1], sys.stdin))
    except (ValueError, OSError, subprocess.CalledProcessError):
        sys.exit("could not verify citations at the supplied commit")
    for citation in citations:
        print(citation)
