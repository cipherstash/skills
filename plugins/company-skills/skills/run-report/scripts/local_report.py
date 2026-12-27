"""Publish a private Markdown report from stdin or verify an existing report."""

import argparse
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile


def require_owned_file(info):
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid():
        raise PermissionError("report must be a regular file owned by the current user")


def require_private(info):
    require_owned_file(info)
    if stat.S_IMODE(info.st_mode) != 0o600:
        raise PermissionError("report mode must be 0600")


def write_report(path, replace):
    previous = None
    if replace:
        previous = path.lstat()
        require_owned_file(previous)

    fd, temporary = tempfile.mkstemp(prefix=".report-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as output:
            os.fchmod(output.fileno(), 0o600)
            require_private(os.fstat(output.fileno()))
            shutil.copyfileobj(sys.stdin.buffer, output)
            output.flush()
            os.fsync(output.fileno())

        if previous is None:
            os.link(temporary, path)
        else:
            if path.lstat() != previous:
                raise PermissionError("report changed during replacement")
            os.replace(temporary, path)
            temporary = None
        require_private(path.lstat())
    finally:
        if temporary is not None:
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    write = commands.add_parser("write")
    write.add_argument("path", type=Path)
    write.add_argument("--replace-verified", action="store_true")
    commands.add_parser("verify").add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "write":
            write_report(args.path, args.replace_verified)
        else:
            require_private(args.path.lstat())
    except OSError as error:
        print(f"Local report delivery failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
