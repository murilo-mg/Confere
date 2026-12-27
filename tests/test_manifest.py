from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from confere.domain.contracts import (
    CellRef,
    CheckStatus,
    ComparisonKind,
    FieldCheck,
    FileFormat,
    Manifest,
    Profile,
    RecordRef,
    Result,
    Source,
    Status,
)

ROOT = Path(__file__).resolve().parents[1]


def row(source_id: str, number: int) -> RecordRef:
    return RecordRef(
        source_id=source_id,
        format=FileFormat.CSV,
        row=number,
        line_start=number,
        line_end=number,
    )


def source(identifier: str) -> Source:
    return Source(
        source_id=identifier,
        filename=f"{identifier}.csv",
        format=FileFormat.CSV,
        sha256="a" * 64,
        size_bytes=200,
    )


@pytest.fixture
def manifest() -> Manifest:
    profile = Profile.model_validate_json(
        (ROOT / "examples/pedidos_notas/profile.json").read_bytes()
    )
    a, b = row("a", 2), row("b", 2)
    left = CellRef(record=a, column=2)
    right = CellRef(record=b, column=2)
    check = FieldCheck(
        rule_id="valor",
        kind=ComparisonKind.DECIMAL,
        status=CheckStatus.DIVERGENT,
        left=left,
        right=right,
        value_left="450.00",
        value_right="475.00",
        difference=Decimal("25.00"),
    )
    result = Result(
        result_id="r1",
        status=Status.DIVERGENT,
        key=("002",),
        left=(a,),
        right=(b,),
        evidence=(CellRef(record=a, column=1), CellRef(record=b, column=1), left, right),
        checks=(check,),
    )
    return Manifest(
        run_id="run-1",
        software_version="0.1.0",
        profile=profile,
        left=source("a"),
        right=source("b"),
        input_rows_left=1,
        input_rows_right=1,
        results=(result,),
    )


def test_manifest_round_trip(manifest: Manifest) -> None:
    assert Manifest.model_validate_json(manifest.model_dump_json()) == manifest
    assert '"difference":"25.00"' in manifest.model_dump_json()


def test_manifest_rejects_missing_rows(manifest: Manifest) -> None:
    data = manifest.model_dump()
    data["input_rows_left"] = 2
    with pytest.raises(ValidationError, match="contagem"):
        Manifest.model_validate(data)


def test_manifest_rejects_duplicate_record(manifest: Manifest) -> None:
    data = manifest.model_dump()
    second = dict(data["results"][0], result_id="r2", key=("003",))
    data["results"] += (second,)
    data["input_rows_left"] = data["input_rows_right"] = 2
    with pytest.raises(ValidationError, match="mais de uma vez"):
        Manifest.model_validate(data)


def test_manifest_requires_key_evidence(manifest: Manifest) -> None:
    data = manifest.model_dump()
    data["results"][0]["evidence"] = data["results"][0]["evidence"][2:]
    with pytest.raises(ValidationError, match="colunas de chave"):
        Manifest.model_validate(data)


def test_status_must_agree_with_field_checks(manifest: Manifest) -> None:
    data = manifest.model_dump()
    data["results"][0]["status"] = Status.MATCHED
    with pytest.raises(ValidationError, match="contradiz"):
        Manifest.model_validate(data)


def test_duplicate_cannot_be_marked_matched(manifest: Manifest) -> None:
    data = manifest.model_dump()
    result = data["results"][0]
    extra = row("b", 3)
    result["right"] += (extra.model_dump(),)
    result["evidence"] += (CellRef(record=extra, column=1).model_dump(),)
    data["input_rows_right"] = 2
    with pytest.raises(ValidationError, match="par inequívoco"):
        Manifest.model_validate(data)


def test_invalid_cannot_carry_arithmetic(manifest: Manifest) -> None:
    data = manifest.results[0].checks[0].model_dump()
    data["status"] = CheckStatus.INVALID
    data["reason"] = "Campo ausente"
    with pytest.raises(ValidationError, match="não pode produzir diferença"):
        FieldCheck.model_validate(data)


def test_arithmetic_not_just_shape(manifest: Manifest) -> None:
    data = manifest.results[0].checks[0].model_dump()
    data["difference"] = Decimal("24")
    with pytest.raises(ValidationError, match="B menos A"):
        FieldCheck.model_validate(data)
    data.update(
        value_left="-9999999999999999.99999999",
        value_right="9999999999999999.99999999",
        difference=Decimal("19999999999999999.99999998"),
    )
    assert FieldCheck.model_validate(data).difference == Decimal("19999999999999999.99999998")


def test_manifest_checks_tolerance(manifest: Manifest) -> None:
    data = manifest.model_dump()
    result = data["results"][0]
    result["status"] = Status.MATCHED
    result["checks"][0]["status"] = CheckStatus.MATCHED
    with pytest.raises(ValidationError, match="contradiz a regra"):
        Manifest.model_validate(data)


def test_missing_row_cannot_be_hidden(manifest: Manifest) -> None:
    data = manifest.model_dump()
    data["profile"]["left"]["last_data_row"] = 3
    with pytest.raises(ValidationError, match="integralmente"):
        Manifest.model_validate(data)


def test_duplicate_evidence(manifest: Manifest) -> None:
    data = manifest.results[0].model_dump()
    data["evidence"] += (data["evidence"][0],)
    with pytest.raises(ValidationError, match="evidência repetida"):
        Result.model_validate(data)


def test_invalid_pair_requires_checks(manifest: Manifest) -> None:
    data = manifest.results[0].model_dump()
    data.update(status=Status.INVALID, checks=(), reason="Erro")
    with pytest.raises(ValidationError, match="exige par e verificações"):
        Result.model_validate(data)


def test_date_difference_must_be_correct(manifest: Manifest) -> None:
    data = manifest.results[0].checks[0].model_dump()
    data.update(
        kind=ComparisonKind.DATE,
        value_left="2024-02-28",
        value_right="2024-03-01",
        difference=None,
        difference_days=1,
    )
    with pytest.raises(ValidationError, match="B menos A"):
        FieldCheck.model_validate(data)
    data["difference_days"] = 2
    assert FieldCheck.model_validate(data).difference_days == 2
    data["value_left"] = "20240228"
    with pytest.raises(ValidationError, match="canônica"):
        FieldCheck.model_validate(data)


def test_csv_physical_overlap_and_logical_gap(manifest: Manifest) -> None:
    data = manifest.model_dump()
    result = data["results"][0]
    # A primeira linha lógica ocupa duas linhas físicas.
    result["left"][0]["line_end"] = 3
    for cell in result["evidence"]:
        if cell["record"]["source_id"] == "a":
            cell["record"]["line_end"] = 3
    result["checks"][0]["left"]["record"]["line_end"] = 3
    next_row = row("a", 3)
    data["results"] += (
        Result(
            result_id="r2",
            status=Status.ONLY_LEFT,
            key=("003",),
            left=(next_row,),
            evidence=(CellRef(record=next_row, column=1),),
        ).model_dump(),
    )
    data["input_rows_left"] = 2
    with pytest.raises(ValidationError, match="sobrepostas"):
        Manifest.model_validate(data)
    next_row = row("a", 4)
    data["results"][1]["left"] = (next_row.model_dump(),)
    data["results"][1]["evidence"] = (CellRef(record=next_row, column=1).model_dump(),)
    with pytest.raises(ValidationError, match="lacuna"):
        Manifest.model_validate(data)


def test_tolerance_boundary_is_inclusive(manifest: Manifest) -> None:
    data = manifest.model_dump()
    result = data["results"][0]
    result["checks"][0]["value_right"] = "450.01"
    result["checks"][0]["difference"] = Decimal("0.01")
    result["checks"][0]["status"] = CheckStatus.MATCHED
    result["status"] = Status.MATCHED
    assert Manifest.model_validate(data).results[0].status is Status.MATCHED
    result["checks"][0]["value_right"] = "449.98"
    result["checks"][0]["difference"] = Decimal("-0.02")
    with pytest.raises(ValidationError, match="contradiz a regra"):
        Manifest.model_validate(data)


def test_pending_check_cannot_hide_confirmed_pair_or_invalid_canonical_value(manifest):
    data = manifest.results[0].checks[0].model_dump()
    data.update(status=CheckStatus.INVALID, reason="pending", difference=None)
    with pytest.raises(ValidationError, match="ambos"):
        FieldCheck.model_validate(data)
    data["value_right"] = None
    data["value_left"] = "not-a-decimal"
    with pytest.raises(ValidationError):
        FieldCheck.model_validate(data)
    data["value_left"] = "1.00"
    assert FieldCheck.model_validate(data).value_left == "1.00"
    data.update(kind=ComparisonKind.DATE, value_left="2024-02-30")
    with pytest.raises(ValidationError):
        FieldCheck.model_validate(data)
