#!/usr/bin/env python3
"""Check the commits a skill is about to push. Requires Git and Python 3.9+.

Usage: signatures.py BASE [HEAD]
BASE and HEAD name commits. HEAD defaults to the current checkout. Prints the
range's commit IDs, signature statuses, authors and subjects. Exits 1 on an
unsigned commit or Git error, 2 on bad usage. Changes no refs or commits.
"""

import argparse
import subprocess
import sys


def commit(revision):
    return subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}"], text=True
    ).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("base")
    parser.add_argument("head", nargs="?", default="HEAD")
    args = parser.parse_args()
    try:
        base, head = commit(args.base), commit(args.head)
        rows = subprocess.check_output(
            ["git", "log", "--no-color", "--no-show-signature", "--format=%G? %H %an %s", f"{base}..{head}", "--"]
        )
    except (OSError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
    sys.stdout.buffer.write(rows)
    if any(line.startswith(b"N ") for line in rows.split(b"\n")):
        print("Unsigned commits in the outgoing range", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
