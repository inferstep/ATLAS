"""Storage for the key that a client sends to the ATLAS endpoint."""

import contextlib
import os
import secrets
import shlex
import stat
import tempfile
from pathlib import Path

from atlas import compose


def key_path(atlas_root: str) -> Path:
    return compose.key_folder(atlas_root) / "endpoint-key"


def _check_directory(directory: Path) -> None:
    status = directory.lstat()
    if not stat.S_ISDIR(status.st_mode):
        raise NotADirectoryError(f"{directory} must be a directory, not a symbolic link or a file. "
                                 "Fix: put a directory with mode 0700 in its place.")
    # The setgid bit only gives new files the group of the folder. It opens the folder to no one.
    # X_OK, not W_OK: a 0700 folder of yours on a read-only filesystem must stay readable.
    if status.st_mode & ~stat.S_ISGID == (stat.S_IFDIR | 0o700) and os.access(directory, os.X_OK):
        return
    problem = f"{directory} must be a private directory with mode 0700."
    folder = shlex.quote(str(directory))
    if not hasattr(os, "getuid"):  # non-POSIX host: it has no owner to compare and no chmod fix
        raise PermissionError(problem)
    if status.st_uid == os.getuid():
        raise PermissionError(f"{problem} Fix: chmod 700 {folder}")
    # Docker makes a folder it bind-mounts as root when the folder does not exist yet.
    raise PermissionError(f"{problem} It belongs to uid {status.st_uid}. "
                          f"Fix: sudo chown -R {os.getuid()}:{os.getgid()} {folder} && chmod 700 {folder}")


def read_key(path: Path) -> str:
    _check_directory(path.parent)
    if path.lstat().st_mode != (stat.S_IFREG | 0o600):
        raise PermissionError(f"{path} must be a regular file with mode 0600. "
                              f"Fix: chmod 600 {shlex.quote(str(path))}")
    value = path.read_bytes()
    if not value or not all(33 <= byte <= 126 for byte in value):
        raise ValueError(f"Invalid key in {path}. Run `atlas key --new`.")
    return value.decode("ascii")


def prepare_directory(directory: Path) -> None:
    """Make the key folder if it is missing, and refuse it unless only its owner can use it."""
    # A file or a dangling link here makes mkdir fail. The check below names the fix.
    with contextlib.suppress(FileExistsError):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    _check_directory(directory)


def write_private_file(path: Path, content: bytes, *, replace: bool) -> None:
    """Publish content as a mode 0600 file at path. With replace=False an existing file raises FileExistsError."""
    pending = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(pending.name)
    try:
        with pending:
            if stat.S_IMODE(os.fstat(pending.fileno()).st_mode) != 0o600:
                os.fchmod(pending.fileno(), 0o600)
            # Some filesystems accept the mode change and ignore it.
            mode = stat.S_IMODE(os.fstat(pending.fileno()).st_mode)
            if mode != 0o600:
                raise PermissionError(f"{path} would get mode {oct(mode)}, not 0600. The old file is unchanged.")
            pending.write(content)
            pending.flush()
            os.fsync(pending.fileno())
        if replace:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write_key(path: Path, *, rotate: bool = False) -> None:
    """Publish a complete key. Only an explicit rotation can replace an existing key."""
    prepare_directory(path.parent)
    if not rotate and path.exists():
        read_key(path)
        return

    try:
        write_private_file(path, secrets.token_urlsafe(32).encode("ascii"), replace=rotate)
    except FileExistsError:
        # Two setups can both reach this point before either one publishes its key.
        read_key(path)
