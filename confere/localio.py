"""Leitura limitada e consistente de um arquivo regular local."""

import os
import stat
from pathlib import Path


class LocalReadError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def read_regular(path: Path, limit: int) -> tuple[bytes, tuple[int, int]]:
    # O_NONBLOCK evita ficar preso ao abrir FIFO; O_NOFOLLOW rejeita symlink final.
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise LocalReadError("source_type", "é necessário um arquivo regular")
            if before.st_size > limit:
                raise LocalReadError("file_limit", "arquivo excede limite")
            data = stream.read(limit + 1)
            after = os.fstat(stream.fileno())
        if len(data) > limit:
            raise LocalReadError("file_limit", "arquivo excede limite")
        if (
            len(data) != before.st_size
            or before.st_size != after.st_size
            or before.st_mtime_ns != after.st_mtime_ns
            or before.st_ctime_ns != after.st_ctime_ns
        ):
            raise LocalReadError("source_changed", "fonte mudou durante leitura")
        return data, (before.st_dev, before.st_ino)
    except OSError as exc:
        raise LocalReadError("source_io", "não foi possível ler a fonte") from exc
