"""Snapshot limitado em memória. A fonte nunca é aberta para escrita."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from confere.config import Limits
from confere.domain.contracts import FileFormat, Source
from confere.ingest.model import IngestError
from confere.localio import LocalReadError, read_regular


@dataclass(frozen=True, slots=True)
class Snapshot:
    source: Source
    data: bytes
    path: Path
    identity: tuple[int, int]


def _read(path: Path, limit: int) -> tuple[bytes, tuple[int, int]]:
    try:
        return read_regular(path, limit)
    except LocalReadError as exc:
        raise IngestError(exc.code, str(exc)) from exc


def snapshot(path: Path, source_id: str, limits: Limits) -> Snapshot:
    suffix = path.suffix.lower()
    if suffix not in (".xlsx", ".csv"):
        raise IngestError("unsupported_format", "apenas CSV e XLSX")
    data, identity = _read(path, limits.max_file_bytes)
    if not data:
        raise IngestError("empty_file", "arquivo vazio")
    fmt = FileFormat(suffix[1:])
    # XLSX é validado como OOXML, não só por assinatura magic.
    if (fmt is FileFormat.XLSX) != data.startswith(b"PK\x03\x04"):
        raise IngestError("format_mismatch", "extensão incompatível com conteúdo")
    try:
        source = Source(
            source_id=source_id,
            filename=path.name,
            format=fmt,
            sha256=hashlib.sha256(data).hexdigest(),
            size_bytes=len(data),
        )
    except ValueError as exc:
        raise IngestError("source_metadata", "nome ou identificador inválido") from exc
    return Snapshot(source, data, path, identity)


def verify_original(item: Snapshot, limits: Limits) -> None:
    data, identity = _read(item.path, limits.max_file_bytes)
    if identity != item.identity or hashlib.sha256(data).hexdigest() != item.source.sha256:
        raise IngestError("source_changed", "original difere do snapshot")
