"""Diretório de trabalho local privado, com exclusão restrita a execuções gerenciadas."""

import fcntl
import os
import re
import shutil
import stat
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from confere.localio import read_regular

RUN_ID = re.compile(r"[0-9a-f]{32}")
RETENTION_SECONDS = 24 * 60 * 60
MAX_RUNS = 8
MARKER = ".confere-run-v1"


def _private(path: Path, *, directory: bool) -> os.stat_result:
    info = path.lstat()
    mode = info.st_mode
    if (
        not (stat.S_ISDIR(mode) if directory else stat.S_ISREG(mode))
        or info.st_uid != os.geteuid()
        or mode & 0o077
        or (not directory and info.st_nlink != 1)
    ):
        raise ValueError("armazenamento local deve ser privado e regular")
    return info


def private_file(path: Path, payload: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def retained_digest(path: Path) -> str:
    marker = path / "retained"
    _private(marker, directory=False)
    raw, _ = read_regular(marker, 128)
    match = re.fullmatch(rb"confere-retained-v1\n([a-f0-9]{64})\n", raw)
    if not match:
        raise ValueError("marcador de retenção inválido")
    return match[1].decode("ascii")


class Workspace:
    """Uma sessão por raiz privada; não utilizar FS de rede ou ancestrais não confiáveis."""

    def __init__(self, root: Path):
        self.root = root.absolute()
        self.fd: int | None = None

    def __enter__(self):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        _private(self.root, directory=True)
        lock = self.root / ".confere-lock-v1"
        fd = os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            _private(lock, directory=False)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            marker = self.root / ".confere-workspace-v1"
            if not marker.exists():
                if any(path != lock for path in self.root.iterdir()):
                    raise ValueError("escolha um diretório vazio exclusivo do Confere")
                private_file(marker, b"confere-workspace-v1\n")
            _private(marker, directory=False)
            if read_regular(marker, 64)[0] != b"confere-workspace-v1\n":
                raise ValueError("diretório não pertence ao Confere")
        except BaseException:
            os.close(fd)
            raise
        self.fd = fd
        return self

    def __exit__(self, *_):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def _locked(self):
        if self.fd is None:
            raise ValueError("espaço de trabalho não está bloqueado")

    def path(self, run_id: str) -> Path:
        self._locked()
        if not RUN_ID.fullmatch(run_id):
            raise ValueError("identificador de execução inválido")
        path = self.root / f"run-{run_id}"
        _private(path, directory=True)
        marker = path / MARKER
        _private(marker, directory=False)
        if read_regular(marker, 64)[0] != run_id.encode("ascii"):
            raise ValueError("execução não reconhecida")
        return path

    def list(self) -> list[dict]:
        self._locked()
        result = []
        for path in sorted(self.root.iterdir()):
            if not path.name.startswith("run-") or not RUN_ID.fullmatch(path.name[4:]):
                continue
            run_id = path.name[4:]
            self.path(run_id)  # falhar, não remover dados não reconhecidos
            created = (path / MARKER).stat().st_mtime
            kept = path / "retained"
            item = {"run_id": run_id, "retained": False}
            for field, stamp in (
                ("created", int(created)),
                ("cleanup", int(created) + RETENTION_SECONDS),
            ):
                item[field + "_unix"] = stamp
                item[field + "_local"] = (
                    datetime.fromtimestamp(stamp, UTC).astimezone().strftime("%d/%m %H:%M")
                )
            if kept.exists() or kept.is_symlink():
                try:
                    retained_digest(path)
                except (OSError, ValueError):
                    item["warning"] = "invalid_retention"
                else:
                    item["retained"] = True
            result.append(item)
        return result

    def create(self) -> Path:
        if len(self.list()) >= MAX_RUNS:
            raise ValueError("limite de execuções locais; remova uma execução antiga")
        run_id = uuid4().hex
        path = self.root / f"run-{run_id}"
        path.mkdir(mode=0o700)
        private_file(path / MARKER, run_id.encode("ascii"))
        return path

    def remove(self, run_id: str) -> None:
        if not shutil.rmtree.avoids_symlink_attacks:
            raise ValueError("exclusão segura não suportada")
        shutil.rmtree(self.path(run_id))

    def purge_expired(self, *, now: float | None = None) -> int:
        now = time.time() if now is None else now
        expired = [run["run_id"] for run in self.list() if now >= run["cleanup_unix"]]
        for run_id in expired:
            self.remove(run_id)
        return len(expired)
