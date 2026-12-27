"""Publicação local sem substituir arquivos existentes (Linux/POSIX com hard links)."""

import os
import stat
from pathlib import Path
from uuid import uuid4

from confere.engine import Comparison
from confere.ingest.model import IngestError


def write_manifest(comparison: Comparison, path: Path) -> None:
    if path.suffix.lower() != ".json":
        raise IngestError("manifest_path", "destino deve ser um arquivo .json")
    if (
        not all(operation in os.supports_dir_fd for operation in (os.open, os.link, os.unlink))
        or os.link not in os.supports_follow_symlinks
        or not hasattr(os, "O_NOFOLLOW")
        or not hasattr(os, "O_DIRECTORY")
    ):
        raise IngestError("manifest_platform", "publicação segura não suportada nesta plataforma")
    # Não seguir symlink no componente final do diretório; prender o diretório aberto.
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    temporary = f".confere-{uuid4().hex}.tmp"
    created = False
    try:
        info = os.fstat(directory)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o022:
            raise IngestError(
                "manifest_directory", "destino deve pertencer ao operador, sem escrita de terceiros"
            )
        fd = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=directory,
        )
        created = True
        with os.fdopen(fd, "wb") as stream:
            stream.write(comparison.payload)
            stream.flush()
            os.fsync(stream.fileno())
        # link() falha se o nome já existe, inclusive symlinks quebrados.
        # Mesmo diretório/sistema de arquivos: publicação atômica sem substituir.
        try:
            os.link(
                temporary,
                path.name,
                src_dir_fd=directory,
                dst_dir_fd=directory,
                follow_symlinks=False,
            )
        except FileExistsError as exc:
            raise IngestError("manifest_exists", "destino já existe; não será substituído") from exc
    finally:
        try:
            if created:
                os.unlink(temporary, dir_fd=directory)
        finally:
            os.close(directory)
