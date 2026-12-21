from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import TypeAdapter, ValidationError

from confere.domain.contracts import (
    CellRef,
    CellState,
    CellValue,
    CsvDialect,
    ExactDecimal,
    FileFormat,
    Layout,
    Profile,
    RawCell,
    RawKind,
    RecordRef,
    Review,
    ReviewDecision,
    Source,
)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def profile_data() -> dict:
    return Profile.model_validate_json(
        (ROOT / "examples/pedidos_notas/profile.json").read_bytes()
    ).model_dump(mode="json")


def parse(profile: dict) -> Profile:
    import json

    return Profile.model_validate_json(json.dumps(profile))


@pytest.mark.parametrize("name", ["pedidos_notas", "estoque"])
def test_sample_profiles(name: str) -> None:
    profile = Profile.model_validate_json((ROOT / f"examples/{name}/profile.json").read_bytes())
    assert Profile.model_validate_json(profile.model_dump_json()) == profile


def test_unknown_option_rejected(profile_data: dict) -> None:
    profile_data["run_python"] = "not allowed"
    with pytest.raises(ValidationError):
        parse(profile_data)


def test_unapproved_cardinality_rejected(profile_data: dict) -> None:
    profile_data["cardinality"] = "1:N"
    with pytest.raises(ValidationError):
        parse(profile_data)


@pytest.mark.parametrize("value", [-1, -0.01, 0.01, "0,01", "NaN", "Infinity", "-0.01", "1e2"])
def test_bad_tolerance_rejected(profile_data: dict, value: object) -> None:
    profile_data["comparisons"][0]["absolute_tolerance"] = value
    with pytest.raises(ValidationError):
        parse(profile_data)


def test_decimal_tolerance_exact(profile_data: dict) -> None:
    profile_data["comparisons"][0]["absolute_tolerance"] = "0.01"
    profile = parse(profile_data)
    assert profile.comparisons[0].absolute_tolerance == Decimal("0.01")
    with pytest.raises(ValidationError):
        profile.version = 2  # frozen


def test_out_of_region_key(profile_data: dict) -> None:
    profile_data["keys"][0]["left"]["index"] = 4
    with pytest.raises(ValidationError):
        parse(profile_data)


def test_repeated_rule(profile_data: dict) -> None:
    profile_data["comparisons"] *= 2
    with pytest.raises(ValidationError):
        parse(profile_data)


def test_repeated_key_column(profile_data: dict) -> None:
    profile_data["keys"] *= 2
    with pytest.raises(ValidationError):
        parse(profile_data)


def test_conflicting_header(profile_data: dict) -> None:
    profile_data["comparisons"][0]["left"] = {"index": 1, "header": "Outro"}
    with pytest.raises(ValidationError):
        parse(profile_data)


def test_invalid_layout(profile_data: dict) -> None:
    profile_data["left"]["first_data_row"] = profile_data["left"]["header_row"]
    with pytest.raises(ValidationError):
        parse(profile_data)


def test_csv_coordinates_require_physical_lines() -> None:
    with pytest.raises(ValidationError):
        RecordRef(source_id="a", format=FileFormat.CSV, row=2)
    ref = RecordRef(source_id="a", format=FileFormat.CSV, row=2, line_start=2, line_end=4)
    assert ref.row == 2 and ref.line_end == 4


def test_xlsx_reference_requires_sheet() -> None:
    with pytest.raises(ValidationError):
        RecordRef(source_id="a", format=FileFormat.XLSX, row=2)


def test_filename_must_not_contain_paths() -> None:
    for name in ("../dados.csv", "C:\\dados.csv", "a.xlsx"):
        with pytest.raises(ValidationError):
            Source(
                source_id="a", filename=name, format=FileFormat.CSV, sha256="a" * 64, size_bytes=1
            )


def test_value_zero_missing_and_formula_are_distinct() -> None:
    ref = CellRef(
        record=RecordRef(source_id="a", format=FileFormat.XLSX, row=3, sheet="Dados"), column=1
    )
    zero = CellValue(
        source=RawCell(ref=ref, kind=RawKind.NUMBER, text="0"),
        state=CellState.PRESENT,
        normalized="0",
    )
    missing = CellValue(
        source=RawCell(ref=ref, kind=RawKind.BLANK, text=None), state=CellState.MISSING
    )
    formula = CellValue(
        source=RawCell(ref=ref, kind=RawKind.FORMULA, text="=1+1"),
        state=CellState.FORMULA,
        reason="Não calculada",
    )
    assert zero.normalized == "0"
    assert missing.normalized is None
    assert formula.normalized is None
    with pytest.raises(ValidationError):
        CellValue(source=missing.source, state=CellState.MISSING, normalized="0")


def test_review_requires_timezone() -> None:
    with pytest.raises(ValidationError):
        Review(
            review_id="v1",
            run_id="run",
            result_id="r1",
            decision=ReviewDecision.INVESTIGATE,
            created_at=datetime(2026, 12, 21),
        )


@given(st.integers(min_value=-(10**12), max_value=10**12))
def test_decimal_round_trip(cents: int) -> None:
    original = Decimal(cents).scaleb(-8)
    adapter = TypeAdapter(ExactDecimal)
    encoded = adapter.dump_json(original)
    assert adapter.validate_json(encoded) == original


@given(st.floats(allow_nan=False, allow_infinity=False, width=32))
def test_float_is_never_accepted(value: float) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(ExactDecimal).validate_python(value)


def test_decimal_schema_and_tiny_values() -> None:
    adapter = TypeAdapter(ExactDecimal)
    assert adapter.json_schema()["type"] == "string"
    value = Decimal("0.00000001")
    assert adapter.dump_json(value) == b'"0.00000001"'
    assert adapter.validate_json(adapter.dump_json(value)) == value


@pytest.mark.parametrize(
    "value",
    [
        "0.000000000",
        "1.000000000",
        "0001",
        "10000000000000000",
        Decimal("0E-1000"),
        Decimal("1E+1000"),
        Decimal("NaN"),
    ],
)
def test_decimal_bounds_include_zero_and_trailing_digits(value: object) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(ExactDecimal).validate_python(value)


def test_model_copy_is_revalidated_at_boundary(profile_data: dict) -> None:
    profile = parse(profile_data)
    with pytest.raises(ValidationError):
        Profile.model_validate(profile.model_copy(update={"version": -1}))
    with pytest.raises(ValidationError):
        Profile.model_validate(
            profile.model_copy(update={"left": profile.left.model_copy(update={"header_row": 0})})
        )


def test_excel_physical_limit() -> None:
    with pytest.raises(ValidationError):
        Layout(
            format=FileFormat.XLSX,
            sheet="Dados",
            header_row=1048577,
            first_data_row=1048578,
            last_column=1,
        )
    with pytest.raises(ValidationError):
        RecordRef(source_id="a", format=FileFormat.XLSX, sheet="Dados", row=1048577)
    with pytest.raises(ValidationError):
        Layout(format=FileFormat.XLSX, sheet="a/b", last_column=1)
    assert (
        Layout(
            format=FileFormat.CSV, csv=CsvDialect(), last_column=1, first_data_row=1048578
        ).first_data_row
        == 1048578
    )


def test_raw_csv_does_not_infer_formula_or_number() -> None:
    ref = CellRef(
        record=RecordRef(source_id="a", format=FileFormat.CSV, row=2, line_start=2, line_end=2),
        column=1,
    )
    assert RawCell(ref=ref, kind=RawKind.TEXT, text="000123").text == "000123"
    assert RawCell(ref=ref, kind=RawKind.TEXT, text="=1+1").kind is RawKind.TEXT
    with pytest.raises(ValidationError):
        RawCell(ref=ref, kind=RawKind.FORMULA, text="=1+1")


def test_right_source_can_have_different_format(profile_data: dict) -> None:
    profile_data["comparisons"][0]["decimal_locale_right"] = "en-US"
    assert parse(profile_data).comparisons[0].decimal_locale_right == "en-US"
    profile_data["comparisons"][0]["date_format_right"] = "%d/%m/%Y"
    with pytest.raises(ValidationError):
        parse(profile_data)


@pytest.mark.parametrize("version", [True, "1", 1.0, 2])
def test_schema_version_is_strict_integer(profile_data: dict, version: object) -> None:
    profile_data["schema_version"] = version
    with pytest.raises(ValidationError):
        parse(profile_data)
