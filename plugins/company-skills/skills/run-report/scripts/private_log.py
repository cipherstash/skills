"""Create, inspect and append to a private run log on POSIX hosts."""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import stat
import sys


@contextmanager
def private_directory(path, create):
    if create:
        # The CLI is single-threaded. Set the mask before creation so even a
        # restrictive inherited mask cannot remove owner access.
        previous = os.umask(0o077)
        try:
            path.mkdir(mode=0o700, exist_ok=True)
        finally:
            os.umask(previous)
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or (stat.S_IMODE(info.st_mode) & ~stat.S_ISGID) != 0o700:
            raise PermissionError("log directory must be private and owned by the effective user")
        yield fd
    finally:
        os.close(fd)


def file_identity(log, identity):
    info = os.fstat(log.fileno())
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.geteuid()
        or stat.S_IMODE(info.st_mode) != 0o600
        or info.st_nlink != 1
    ):
        raise PermissionError("destination must be a private, owner-only regular file")
    actual = f"{info.st_dev}:{info.st_ino}"
    if identity is not None and identity != actual:
        raise PermissionError("destination differs from the verified log")
    return actual


HEADER_LIMIT = 16_384


def log_header(prefix):
    header, separator, _ = prefix.partition(b"\n\n")
    if not separator or not header:
        raise ValueError("log needs a header ending in a blank line within 16 KiB")
    return header


def open_log(path, create, identity):
    if create:
        prefix = sys.stdin.buffer.read(HEADER_LIMIT)
        log_header(prefix)
    flags = os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
    with private_directory(path.parent, create) as directory:
        if create:
            previous = os.umask(0o077)
            try:
                fd = os.open(path.name, flags | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory)
            finally:
                os.umask(previous)
        else:
            fd = os.open(path.name, flags, dir_fd=directory)
        with os.fdopen(fd, "ab") as log:
            file_identity(log, identity)
            if create:
                log.write(prefix)
            log.write(sys.stdin.buffer.read())


def inspect_log(path, identity):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with private_directory(path.parent, False) as directory:
        with os.fdopen(os.open(path.name, flags, dir_fd=directory), "rb") as log:
            actual = file_identity(log, identity)
            header = log_header(log.read(HEADER_LIMIT))
    sys.stdout.buffer.write(actual.encode("ascii") + b"\n" + header + b"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("create", "inspect", "append"))
    parser.add_argument("path", type=Path)
    parser.add_argument("--identity", help="verified device and inode as DEVICE:INODE")
    args = parser.parse_args()
    if args.operation == "append" and not args.identity:
        parser.error("append requires --identity")
    try:
        if args.operation == "inspect":
            inspect_log(args.path, args.identity)
        else:
            open_log(args.path, args.operation == "create", args.identity)
    except (AttributeError, OSError, ValueError) as error:
        parser.exit(1, f"Private run log unavailable: {error}\n")


if __name__ == "__main__":
    main()
