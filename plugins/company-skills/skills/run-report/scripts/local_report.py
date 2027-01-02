"""Publish and verify a private Markdown report, or read it for recovery."""

import argparse
from contextlib import contextmanager
import ctypes
import errno
import fcntl
import os
from pathlib import Path
import secrets
import shutil
import stat
import sys
import time


LOCK_TIMEOUT_SECONDS = 2


def require_no_acl_grant(fd):
    if sys.platform.startswith("linux"):
        # The group mode bits bound the POSIX ACL mask, including named grants.
        return
    if sys.platform != "darwin":
        raise PermissionError("cannot verify this host's file ACLs")

    libc = ctypes.CDLL(None, use_errno=True)
    libc.acl_get_fd_np.argtypes = (ctypes.c_int, ctypes.c_int)
    libc.acl_get_fd_np.restype = ctypes.c_void_p
    libc.acl_get_entry.argtypes = (
        ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p),
    )
    libc.acl_get_tag_type.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_int))
    libc.acl_free.argtypes = (ctypes.c_void_p,)
    acl_type_extended = 0x100
    acl = libc.acl_get_fd_np(fd, acl_type_extended)
    if not acl:
        error = ctypes.get_errno()
        if error == errno.ENOENT:
            return
        raise OSError(error, "cannot verify ACL")
    try:
        entry = ctypes.c_void_p()
        acl_first_entry, acl_next_entry = 0, -1
        result = libc.acl_get_entry(acl, acl_first_entry, ctypes.byref(entry))
        while result == 0:
            tag = ctypes.c_int()
            acl_extended_deny = 2
            if (libc.acl_get_tag_type(entry, ctypes.byref(tag)) != 0
                    or tag.value != acl_extended_deny):
                raise PermissionError("report path has an ACL grant or an unknown ACL entry")
            result = libc.acl_get_entry(acl, acl_next_entry, ctypes.byref(entry))
        if ctypes.get_errno() != errno.EINVAL:
            raise PermissionError("cannot verify ACL entries")
    finally:
        libc.acl_free(acl)


def require_owned_file(info):
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid():
        raise PermissionError("report must be a regular file owned by the current user")


def require_nonempty(fd):
    if os.fstat(fd).st_size == 0:
        raise ValueError("report is empty")


def require_private(fd):
    info = os.fstat(fd)
    require_owned_file(info)
    if stat.S_IMODE(info.st_mode) != 0o600:
        raise PermissionError("report mode must be 0600")
    require_no_acl_grant(fd)


@contextmanager
def report_directory(path, writing):
    if not path.is_absolute() or not path.name or ".." in path.parts:
        raise PermissionError("report requires a canonical absolute path")
    flags = os.O_DIRECTORY | os.O_NOFOLLOW
    ancestor_flags = flags | getattr(os, "O_PATH", os.O_RDONLY)
    directory = os.open(path.anchor, ancestor_flags)
    try:
        for component in (*path.parent.parts[1:], None):
            info = os.fstat(directory)
            if info.st_uid not in (0, os.geteuid()):
                raise PermissionError("report directory must be owned by root or the current user")
            if info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX:
                raise PermissionError("report directory permits other users to change its entries")
            require_no_acl_grant(directory)
            if component is not None:
                child = os.open(component, ancestor_flags, dir_fd=directory)
                os.close(directory)
                directory = child
        lock_directory = os.open(".", flags | os.O_RDONLY, dir_fd=directory)
        os.close(directory)
        directory = lock_directory
        # Coordinate all uses of this helper without leaving a lock file behind.
        operation = fcntl.LOCK_EX if writing else fcntl.LOCK_SH
        deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
        while True:
            try:
                fcntl.flock(directory, operation | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("timed out acquiring the report directory lock") from None
                time.sleep(min(0.05, remaining))
        yield directory
    finally:
        os.close(directory)


def identity(info):
    return ":".join(str(field) for field in (
        info.st_dev, info.st_ino, info.st_ctime_ns, info.st_mtime_ns, info.st_size,
    ))


def current_identity(directory, name):
    return identity(os.stat(name, dir_fd=directory, follow_symlinks=False))


@contextmanager
def open_report(directory, name):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    # Check before opening as well, so an existing special file is never opened.
    require_owned_file(os.stat(name, dir_fd=directory, follow_symlinks=False))
    with os.fdopen(os.open(name, flags, dir_fd=directory), "rb") as report:
        require_owned_file(os.fstat(report.fileno()))
        yield report


def check_report(directory, name, attribute):
    with open_report(directory, name) as report:
        before = identity(os.fstat(report.fileno()))
        if attribute:
            contents = report.read()
        else:
            require_private(report.fileno())
            require_nonempty(report.fileno())
        if (identity(os.fstat(report.fileno())) != before
                or current_identity(directory, name) != before):
            raise PermissionError("report changed during inspection")
        if attribute:
            sys.stdout.buffer.write(contents)
            print(before, file=sys.stderr)


def require_expected_report(directory, name, expected):
    with open_report(directory, name) as report:
        if (identity(os.fstat(report.fileno())) != expected
                or current_identity(directory, name) != expected):
            raise PermissionError("report changed since attribution")


def write_report(directory, name, expected):
    if expected is not None:
        require_expected_report(directory, name, expected)

    temporary = ".report-" + secrets.token_hex(16)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    fd = os.open(temporary, flags, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as output:
            os.fchmod(output.fileno(), 0o600)
            require_private(output.fileno())
            shutil.copyfileobj(sys.stdin.buffer, output)
            output.flush()
            require_nonempty(output.fileno())
            os.fsync(output.fileno())
            require_private(output.fileno())
            if expected is None:
                os.link(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
            else:
                require_expected_report(directory, name, expected)
                os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
                temporary = None
            with open_report(directory, name) as published:
                require_private(published.fileno())
                if not os.path.samestat(os.fstat(output.fileno()), os.fstat(published.fileno())):
                    raise PermissionError("published report has a different identity")
    finally:
        if temporary is not None:
            os.unlink(temporary, dir_fd=directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    write = commands.add_parser("write")
    write.add_argument("path", type=Path)
    write.add_argument("--replace-verified", metavar="IDENTITY")
    commands.add_parser("verify").add_argument("path", type=Path)
    commands.add_parser("attribute").add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        writing = args.command == "write"
        with report_directory(args.path, writing) as directory:
            if writing:
                write_report(directory, args.path.name, args.replace_verified)
            else:
                check_report(directory, args.path.name, args.command == "attribute")
    except (AttributeError, OSError, ValueError) as error:
        print(f"Local report delivery failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
