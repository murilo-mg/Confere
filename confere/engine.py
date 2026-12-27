"""Conferência local 1:1 por chave exata. Nenhuma inferência ou alteração das fontes."""

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import Context, Decimal, Inexact, InvalidOperation, Overflow, Rounded, localcontext
from pathlib import Path
from uuid import uuid4

from confere import __version__
from confere.config import Limits
from confere.domain.contracts import (
    CellRef,
    CellState,
    CellValue,
    CheckStatus,
    ComparisonKind,
    ComparisonRule,
    FieldCheck,
    Manifest,
    Profile,
    RecordRef,
    Result,
    Status,
)
from confere.domain.jsonio import MANIFEST_BYTES, validate_json
from confere.ingest.model import IngestError
from confere.ingest.pipeline import PreparedRegion, PreparedRow, open_pair

# Tetos locais de engenharia (não são limites de compatibilidade da ingestão).
MAX_COMPARE_ROWS = 20_000
MAX_COMPARE_VALUES = 100_000
MAX_COMPARE_BYTES = 16 * 1024 * 1024
assert MAX_COMPARE_BYTES <= MANIFEST_BYTES


def _context() -> Context:
    # Até 16 dígitos inteiros + 8 decimais por valor e 10 mil pares.
    return Context(prec=40, traps=[Inexact, Rounded, InvalidOperation, Overflow])


def _decimal_text(value: Decimal) -> str:
    # Canonizar sinal de zero, preservar escala e evitar notação científica.
    return format(value.copy_abs() if value.is_zero() else value, "f")


@dataclass(frozen=True, slots=True)
class _Value:
    state: CellState
    normalized: str | None
    reason: str | None

    @classmethod
    def project(cls, value: CellValue) -> "_Value":
        return cls(value.state, value.normalized, value.reason)

    def pending_reason(self) -> str:
        return f"{self.state.value}:{self.reason or 'sem_valor'}"


@dataclass(frozen=True, slots=True)
class _Row:
    record: RecordRef
    key: tuple[str, ...] | None
    key_reason: str | None
    fields: tuple[_Value, ...]

    @classmethod
    def project(cls, row: PreparedRow) -> "_Row":
        pending = [
            f"k{i}:{_Value.project(value).pending_reason()}"
            for i, value in enumerate(row.keys, 1)
            if value.state is not CellState.PRESENT
        ]
        return cls(
            row.record,
            row.key,
            ";".join(pending) or None,
            tuple(_Value.project(value) for _, value in row.fields),
        )


@dataclass(slots=True)
class _Group:
    left: list[_Row] = field(default_factory=list)
    right: list[_Row] = field(default_factory=list)


def _index(
    region: PreparedRegion, groups: dict[tuple[str, ...], _Group], pending: list[_Row]
) -> None:
    count = 0
    for prepared in region.rows():
        row = _Row.project(prepared)
        count += 1
        if row.key is None:
            pending.append(row)
        else:
            group = groups.get(row.key)
            if group is None:
                group = groups[row.key] = _Group()
            (group.right if region.right else group.left).append(row)
    if count != region.count:
        raise IngestError("region_count", "contagem independente difere dos registros lidos")


def _check(rule: ComparisonRule, left: _Row, right: _Row, a: _Value, b: _Value) -> FieldCheck:
    kwargs = {
        "rule_id": rule.rule_id,
        "kind": rule.kind,
        "left": CellRef(record=left.record, column=rule.left.index),
        "right": CellRef(record=right.record, column=rule.right.index),
        "value_left": a.normalized,
        "value_right": b.normalized,
    }
    if a.state is not CellState.PRESENT or b.state is not CellState.PRESENT:
        reasons = [
            f"{side}:{value.pending_reason()}"
            for side, value in (("left", a), ("right", b))
            if value.state is not CellState.PRESENT
        ]
        return FieldCheck(**kwargs, status=CheckStatus.INVALID, reason=";".join(reasons))
    assert a.normalized is not None and b.normalized is not None
    if rule.kind is ComparisonKind.DECIMAL:
        assert rule.absolute_tolerance is not None
        with localcontext(_context()):
            delta = Decimal(b.normalized) - Decimal(a.normalized)
        matches = delta.copy_abs() <= rule.absolute_tolerance
        kwargs["difference"] = Decimal(_decimal_text(delta))
    elif rule.kind is ComparisonKind.DATE:
        assert rule.tolerance_days is not None
        days = (date.fromisoformat(b.normalized) - date.fromisoformat(a.normalized)).days
        matches = abs(days) <= rule.tolerance_days
        kwargs["difference_days"] = days
    else:
        matches = a.normalized == b.normalized
    return FieldCheck(**kwargs, status=CheckStatus.MATCHED if matches else CheckStatus.DIVERGENT)


def _result(number: int, key: tuple[str, ...] | None, group: _Group, profile: Profile) -> Result:
    a, b = group.left, group.right
    checks: tuple[FieldCheck, ...] = ()
    reason = None
    if key is None:
        status = Status.INVALID
        reason = (a or b)[0].key_reason
    elif max(len(a), len(b)) > 1:
        status = Status.DUPLICATE
        reason = "chave_repetida"
    elif not b:
        status = Status.ONLY_LEFT
        reason = "sem_par_direito"
    elif not a:
        status = Status.ONLY_RIGHT
        reason = "sem_par_esquerdo"
    else:
        checks = tuple(
            _check(rule, a[0], b[0], left, right)
            for rule, left, right in zip(profile.comparisons, a[0].fields, b[0].fields, strict=True)
        )
        statuses = {check.status for check in checks}
        if CheckStatus.INVALID in statuses:
            status = Status.INVALID
            reason = "campo_pendente"
        elif CheckStatus.DIVERGENT in statuses:
            status = Status.DIVERGENT
        else:
            status = Status.MATCHED

    evidence = []
    for side, rows in (("left", a), ("right", b)):
        columns = {getattr(mapping, side).index for mapping in profile.keys}
        if checks:
            columns.update(getattr(rule, side).index for rule in profile.comparisons)
        evidence.extend(
            CellRef(record=row.record, column=column) for row in rows for column in sorted(columns)
        )
    return Result(
        result_id=f"r{number:06}",
        status=status,
        key=key,
        left=tuple(row.record for row in a),
        right=tuple(row.record for row in b),
        evidence=tuple(evidence),
        checks=checks,
        reason=reason,
    )


def _build_payload(
    profile: Profile,
    left_path: Path,
    right_path: Path,
    limits: Limits,
    run_id: str,
    byte_limit: int,
) -> bytes:
    with open_pair(profile, left_path, right_path, limits=limits) as (left, right):
        total = left.count + right.count
        if (
            total > MAX_COMPARE_ROWS
            or total * (len(profile.keys) + len(profile.comparisons)) > MAX_COMPARE_VALUES
        ):
            raise IngestError("compare_limit", "região excede orçamento local do motor")
        groups: dict[tuple[str, ...], _Group] = {}
        pending: list[_Row] = []
        _index(left, groups, pending)
        _index(right, groups, pending)
        header = {
            "schema_version": 1,
            "run_id": run_id,
            "software_version": __version__,
            "profile": profile.model_dump(mode="json"),
            "left": left.item.source.model_dump(mode="json"),
            "right": right.item.source.model_dump(mode="json"),
            "input_rows_left": left.count,
            "input_rows_right": right.count,
        }
        payload = bytearray(json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode())
        payload[-1:] = b',"results":['

        def append(result: Result, number: int) -> None:
            raw = result.model_dump_json().encode("utf-8")
            # Contabilizar separador e fechamento, antes de acrescentar ao buffer.
            if len(payload) + len(raw) + (number > 1) + 2 > byte_limit:
                raise IngestError("manifest_limit", "manifesto excede orçamento de saída")
            if number > 1:
                payload.extend(b",")
            payload.extend(raw)

        if len(payload) + 2 > byte_limit:
            raise IngestError("manifest_limit", "manifesto excede orçamento de saída")
        number = 0
        for key in sorted(groups):
            number += 1
            append(_result(number, key, groups[key], profile), number)
        # Ingestão consome A depois B; cada região já está em ordem de linha.
        for row in pending:
            number += 1
            group = _Group(left=[row]) if row.record.source_id == "left" else _Group(right=[row])
            append(_result(number, None, group, profile), number)
        payload.extend(b"]}")
    # open_pair verifica consumo completo e hashes depois do yield.
    return bytes(payload)


@dataclass(frozen=True, slots=True)
class Comparison:
    manifest: Manifest = field(repr=False)
    # Exatamente os bytes que passaram pelo mesmo validador usado pelo CLI.
    payload: bytes = field(repr=False)

    def summary(self, *, show_totals: bool = False) -> dict:
        groups: Counter[str] = Counter()
        left: Counter[str] = Counter()
        right: Counter[str] = Counter()
        rules = {rule.rule_id: Counter() for rule in self.manifest.profile.comparisons}
        decimal_ids = [
            rule.rule_id
            for rule in self.manifest.profile.comparisons
            if rule.kind is ComparisonKind.DECIMAL
        ]
        totals = {rule_id: [Decimal(0), Decimal(0)] for rule_id in decimal_ids}
        valid_pairs = 0
        with localcontext(_context()):
            for result in self.manifest.results:
                status = result.status.value
                groups[status] += 1
                left[status] += len(result.left)
                right[status] += len(result.right)
                valid = result.status in (Status.MATCHED, Status.DIVERGENT)
                valid_pairs += valid
                for check in result.checks:
                    rules[check.rule_id][check.status.value] += 1
                    if show_totals and valid and check.rule_id in totals:
                        assert check.value_left is not None and check.value_right is not None
                        sums = totals[check.rule_id]
                        sums[0] += Decimal(check.value_left)
                        sums[1] += Decimal(check.value_right)
            summary = {
                "run_id": self.manifest.run_id,
                "input_rows_left": self.manifest.input_rows_left,
                "input_rows_right": self.manifest.input_rows_right,
                "result_groups": len(self.manifest.results),
                "groups_by_status": {s.value: groups[s.value] for s in Status},
                "left_rows_by_status": {s.value: left[s.value] for s in Status},
                "right_rows_by_status": {s.value: right[s.value] for s in Status},
                "checks_by_rule": {
                    rule_id: {s.value: counts[s.value] for s in CheckStatus}
                    for rule_id, counts in rules.items()
                },
                "manifest_bytes": len(self.payload),
            }
            if show_totals:
                paired = valid_pairs + sum(
                    result.status is Status.INVALID and result.key is not None
                    for result in self.manifest.results
                )
                summary["decimal_totals"] = {
                    rule_id: {
                        "left": _decimal_text(a),
                        "right": _decimal_text(b),
                        "difference": _decimal_text(b - a),
                        "included_pairs": valid_pairs,
                        "excluded_invalid_pairs": paired - valid_pairs,
                        "scope": "somente pares integralmente válidos; não é saldo das fontes",
                    }
                    for rule_id, (a, b) in totals.items()
                }
        return summary


def compare_pair(
    profile: Profile,
    left_path: Path,
    right_path: Path,
    *,
    limits: Limits | None = None,
    run_id: str | None = None,
    byte_limit: int = MAX_COMPARE_BYTES,
) -> Comparison:
    """Uma falha de leitura, orçamento ou contrato nunca devolve sucesso parcial."""
    if type(byte_limit) is not int or not 1 <= byte_limit <= MAX_COMPARE_BYTES:
        raise ValueError("limite de saída fora do orçamento do motor")
    profile = Profile.model_validate(profile)
    payload = _build_payload(
        profile,
        left_path,
        right_path,
        limits or Limits.from_env(),
        uuid4().hex if run_id is None else run_id,
        byte_limit,
    )
    manifest = validate_json(Manifest, payload, max_bytes=byte_limit)
    return Comparison(manifest, payload)
