"""Processo filho do workbench. Não oferece endpoint nem executa código das planilhas."""

import hashlib
import json
import os
import resource
import signal
import sys
from dataclasses import fields
from pathlib import Path

from confere.config import Limits
from confere.domain.contracts import (
    SHA256,
    Contract,
    Identifier,
    NonNegative,
    Positive,
    Profile,
    Source,
)
from confere.domain.jsonio import PROFILE_BYTES, validate_json
from confere.engine import MAX_COMPARE_ROWS, MAX_COMPARE_VALUES, compare_pair
from confere.ingest.model import IngestError
from confere.ingest.pipeline import prepare_pair
from confere.localio import read_regular
from confere.manifest_output import write_manifest
from confere.workspace import private_file

REPORT_BYTES = 2 * 1024 * 1024
MEMORY_BYTES = 768 * 1024 * 1024
FILE_BYTES = 32 * 1024 * 1024
CPU_SECONDS = 45
CHILD_WALL_SECONDS = 65


def capped_limits() -> Limits:
    defaults = Limits()
    configured = Limits.from_env()
    return Limits(
        **{
            f.name: min(getattr(defaults, f.name), getattr(configured, f.name))
            for f in fields(Limits)
        }
    )


def worker_env(run: Path) -> dict[str, str]:
    limits = capped_limits()
    return {
        "LANG": "C.UTF-8",
        "TMPDIR": str(run),
        **{"CONFERE_" + f.name.upper(): str(getattr(limits, f.name)) for f in fields(limits)},
    }


def set_limits() -> None:
    for kind, ceiling in (
        (resource.RLIMIT_AS, MEMORY_BYTES),
        (resource.RLIMIT_FSIZE, FILE_BYTES),
        (resource.RLIMIT_CPU, CPU_SECONDS),
        (resource.RLIMIT_CORE, 0),
    ):
        inherited = resource.getrlimit(kind)
        cap = min(n for n in (*inherited, ceiling) if n != resource.RLIM_INFINITY)
        resource.setrlimit(kind, (cap, cap))


def _read_profile(path: Path) -> tuple[Profile, str]:
    raw, _ = read_regular(path, PROFILE_BYTES)
    return validate_json(Profile, raw, max_bytes=PROFILE_BYTES), hashlib.sha256(raw).hexdigest()


class PreparedSide(Contract):
    source: Source
    input_rows: NonNegative
    rows_with_valid_key: NonNegative
    rows_ready: NonNegative
    rows_pending: NonNegative
    mapped_states: dict[str, NonNegative]
    preview: tuple[()]  # prévia operacional nunca contém valores


class Preflight(Contract):
    profile_id: Identifier
    profile_version: Positive
    profile: Profile
    profile_sha256: SHA256
    left: PreparedSide
    right: PreparedSide


def read_report(path: Path) -> dict:
    raw, _ = read_regular(path / "preflight.json", REPORT_BYTES)
    value = validate_json(Preflight, raw, max_bytes=REPORT_BYTES)
    if (
        value.profile_id != value.profile.profile_id
        or value.profile_version != value.profile.version
        or any(
            side.rows_ready + side.rows_pending != side.input_rows
            or side.rows_ready > side.rows_with_valid_key
            or side.rows_with_valid_key > side.input_rows
            for side in (value.left, value.right)
        )
    ):
        raise ValueError("prévia incompatível")
    return value.model_dump(mode="json")


def verify_result(manifest, report: dict) -> None:
    if (
        manifest.profile.model_dump(mode="json") != report["profile"]
        or manifest.left.model_dump(mode="json") != report["left"]["source"]
        or manifest.right.model_dump(mode="json") != report["right"]["source"]
        or manifest.input_rows_left != report["left"]["input_rows"]
        or manifest.input_rows_right != report["right"]["input_rows"]
    ):
        raise IngestError("source_changed", "fontes ou perfil diferem da confirmação")


def execute(stage: str, run: Path, profile_path: Path, left: Path, right: Path) -> None:
    # Limites fixos do workbench: não herdar aumentos arbitrários do ambiente.
    profile, profile_hash = _read_profile(profile_path)
    limits = capped_limits()
    if stage == "prepare":
        report = prepare_pair(profile, left, right, limits=limits, preview=0)
        count = report["left"]["input_rows"] + report["right"]["input_rows"]
        if (
            count > MAX_COMPARE_ROWS
            or count * (len(profile.keys) + len(profile.comparisons)) > MAX_COMPARE_VALUES
        ):
            raise IngestError("compare_limit", "regiões excedem o orçamento de comparação")
        report.update(profile=profile.model_dump(mode="json"), profile_sha256=profile_hash)
        raw = json.dumps(report, ensure_ascii=False).encode()
        if len(raw) > REPORT_BYTES:
            raise ValueError("prévia excede limite")
        private_file(run / "preflight.json", raw)
    elif stage == "compare":
        report = read_report(run)
        if profile_hash != report["profile_sha256"]:
            raise IngestError("source_changed", "perfil mudou após confirmação")
        comparison = compare_pair(
            profile, left, right, limits=limits, run_id=run.name.removeprefix("run-")
        )
        verify_result(comparison.manifest, report)
        # Conferir o perfil original novamente, assim como o motor faz com as fontes.
        if _read_profile(profile_path)[1] != profile_hash:
            raise IngestError("source_changed", "perfil mudou durante a comparação")
        write_manifest(comparison, run / "result.manifest.json")
    else:
        raise ValueError("etapa inválida")


def main() -> int:
    os.umask(0o077)
    signal.alarm(CHILD_WALL_SECONDS)  # prazo mesmo se o servidor pai cair
    try:
        set_limits()
        stage, root, profile, left, right = sys.argv[1:]
        run = Path(root)
        execute(stage, run, Path(profile), Path(left), Path(right))
    except IngestError as exc:
        private_file(
            run / "error.json",
            json.dumps(
                {"code": exc.code, "side": exc.side, "row": exc.row, "column": exc.column}
            ).encode(),
        )
        return 1
    except (ValueError, OSError, MemoryError, RecursionError):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
