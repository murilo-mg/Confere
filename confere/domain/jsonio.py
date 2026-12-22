"""Fronteira JSON estrita para arquivos locais, não uma API de upload."""

import json
from pathlib import Path

from confere.domain.contracts import Contract
from confere.localio import read_regular

PROFILE_BYTES = 256 * 1024
MANIFEST_BYTES = 64 * 1024 * 1024


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("chave JSON repetida")
        result[name] = value
    return result


def _reject_constant(_: str) -> None:
    raise ValueError("constante JSON não finita")


def validate_json[Model: Contract](model: type[Model], raw: bytes, *, max_bytes: int) -> Model:
    if len(raw) > max_bytes:
        raise ValueError("contrato excede o limite de bytes")
    # Primeiro verificar sintaxe e chaves repetidas, incluindo objetos aninhados.
    # Depois validar diretamente como JSON para manter a semântica estrita do Pydantic.
    json.loads(
        raw.decode("utf-8"), object_pairs_hook=_unique_object, parse_constant=_reject_constant
    )
    return model.model_validate_json(raw)


def read_contract[Model: Contract](model: type[Model], path: Path, *, max_bytes: int) -> Model:
    raw, _ = read_regular(path, max_bytes)
    return validate_json(model, raw, max_bytes=max_bytes)
