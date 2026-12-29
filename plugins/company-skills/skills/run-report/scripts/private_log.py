"""Create and append to a private run log on POSIX hosts."""

import argparse
import os
from pathlib import Path
import stat
import sys


def open_log(path, create, identity):
    flags = os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
    if create:
        path.parent.mkdir(mode=0o700, exist_ok=True)
        flags |= os.O_CREAT | os.O_EXCL
    with os.fdopen(os.open(path, flags, 0o600), "ab") as log:
        info = os.fstat(log.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
        ):
            raise PermissionError("destination must be a private, owner-only regular file")
        if not create and identity != f"{info.st_dev}:{info.st_ino}":
            raise PermissionError("destination differs from the verified log")
        log.write(sys.stdin.buffer.read())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("create", "append"))
    parser.add_argument("path", type=Path)
    parser.add_argument("--identity", help="verified device and inode as DEVICE:INODE")
    args = parser.parse_args()
    if args.operation == "append" and not args.identity:
        parser.error("append requires --identity")
    try:
        open_log(args.path, args.operation == "create", args.identity)
    except (AttributeError, OSError) as error:
        parser.exit(1, f"Private run log unavailable: {error}\n")


if __name__ == "__main__":
    main()
