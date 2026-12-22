from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from confere.domain.contracts import (
    CellRef,
    CellState,
    Column,
    ComparisonKind,
    ComparisonRule,
    FileFormat,
    KeyMapping,
    RawCell,
    RawKind,
    RecordRef,
)
from confere.ingest.normalize import normalize_field, normalize_key

COL = Column(index=1, header="Campo")
KEY = KeyMapping(left=COL, right=COL)
REF = CellRef(
    record=RecordRef(source_id="a", format=FileFormat.XLSX, row=2, sheet="Dados"), column=1
)
NUM = ComparisonRule(
    rule_id="numero",
    left=COL,
    right=COL,
    kind=ComparisonKind.DECIMAL,
    absolute_tolerance=Decimal("0"),
    decimal_locale="pt-BR",
    decimal_locale_right="en-US",
)
DATE = ComparisonRule(
    rule_id="dia",
    left=COL,
    right=COL,
    kind=ComparisonKind.DATE,
    tolerance_days=0,
    date_format="%d/%m/%Y",
    date_format_right="%m/%d/%Y",
)
TEXT = ComparisonRule(
    rule_id="texto", left=COL, right=COL, kind=ComparisonKind.TEXT, trim=True, casefold=True
)


def raw(text, kind=RawKind.TEXT, fmt=None):
    return RawCell(ref=REF, kind=kind, text=text, number_format=fmt)


@pytest.mark.parametrize(
    ("text", "right", "expected"),
    [
        ("1.234,56", False, "1234.56"),
        ("1,234.56", True, "1234.56"),
        ("-0012,30", False, "-12.30"),
        ("+001", False, "1"),
        ("0", True, "0"),
        ("0,00000001", False, "0.00000001"),
        ("9999999999999999,12345678", False, "9999999999999999.12345678"),
    ],
)
def test_decimal_locale(text, right, expected):
    result = normalize_field(raw(text), NUM, right=right)
    assert result.state is CellState.PRESENT and result.normalized == expected


@pytest.mark.parametrize(
    "text",
    [
        "1,234.56",
        "12.34,56",
        "1e3",
        "R$ 10",
        "10%",
        " 1",
        "١",
        "0,000000000",
        "10000000000000000",
        "NaN",
        "1,,2",
        "1" * 130,
    ],
)
def test_no_silent_coercion(text):
    assert normalize_field(raw(text), NUM).state is CellState.INVALID


@pytest.mark.parametrize(
    ("kind", "text", "fmt", "state", "value"),
    [
        (RawKind.NUMBER, "1.234E2", "General", CellState.PRESENT, "123.4"),
        (RawKind.NUMBER, "0.1000000001", "General", CellState.INVALID, None),
        (RawKind.NUMBER, "0.1", "0%", CellState.INVALID, None),
        (RawKind.NUMBER, "1E+999", None, CellState.INVALID, None),
        (RawKind.FORMULA, "=1+1", None, CellState.FORMULA, None),
        (RawKind.ERROR, "#N/A", None, CellState.INVALID, None),
        (RawKind.BOOLEAN, "true", None, CellState.INVALID, None),
        (RawKind.BLANK, None, None, CellState.MISSING, None),
    ],
)
def test_typed_numeric(kind, text, fmt, state, value):
    result = normalize_field(raw(text, kind, fmt), NUM)
    assert result.state is state and result.normalized == value


@pytest.mark.parametrize(
    ("value", "right", "expected"),
    [
        ("29/02/2024", False, "2024-02-29"),
        ("02/29/2024", True, "2024-02-29"),
        ("29/02/2023", False, None),
        ("1/02/2024", False, None),
        ("31/04/2026", False, None),
        ("2026-12-21", False, None),
    ],
)
def test_dates(value, right, expected):
    result = normalize_field(raw(value), DATE, right=right)
    assert result.normalized == expected


def test_date_types_and_keys():
    assert normalize_field(raw("2026-12-22", RawKind.DATE), DATE).normalized == "2026-12-22"
    assert (
        normalize_field(raw("2026-12-22T00:00", RawKind.DATETIME), DATE).state is CellState.INVALID
    )
    assert normalize_field(raw("20240228", RawKind.DATE), DATE).state is CellState.INVALID
    assert normalize_key(raw("0001"), KEY).normalized == "0001"
    assert normalize_key(raw("1", RawKind.NUMBER, "0000"), KEY).state is CellState.INVALID
    assert normalize_key(raw("  "), KEY).state is CellState.MISSING
    assert normalize_key(raw(" 001 "), KEY).normalized == " 001 "
    assert normalize_field(raw("  Straße  "), TEXT).normalized == "strasse"
    assert normalize_field(raw("  "), TEXT).state is CellState.MISSING
    assert normalize_field(raw("false", RawKind.BOOLEAN), TEXT).state is CellState.INVALID
    assert normalize_field(raw("ß" * 32_767), TEXT).state is CellState.INVALID


@given(st.integers(min_value=-(10**13), max_value=10**13))
def test_decimal_roundtrip_generated(cents: int):
    expected = Decimal(cents).scaleb(-2)
    text = f"{expected:.2f}".replace(".", ",")
    normalized = normalize_field(raw(text), NUM).normalized
    assert normalized is not None and Decimal(normalized) == expected


@pytest.mark.parametrize(
    "fmt",
    ["0,", '0.0,,"M"', "$#,##0.00", '0.00" kg"', "0.00;[Red]0.00;", "@", "[>10]0.0;0"],
)
def test_ambiguous_number_formats_are_not_comparable(fmt):
    result = normalize_field(raw("1234", RawKind.NUMBER, fmt), NUM)
    assert result.state is CellState.INVALID
    assert result.reason == "formato_numerico_sem_regra_de_unidade"


@pytest.mark.parametrize("fmt", ["General", "#,##0.00", "0.00;[Red](0.00)", "0.00E+00"])
def test_plain_format_uses_stored_value_without_display_rounding(fmt):
    result = normalize_field(raw("1234.567", RawKind.NUMBER, fmt), NUM)
    assert result.normalized == "1234.567"


@pytest.mark.parametrize("key", ["12\u200b34", "12\u202e34", "12\n34", "12\x7f34", "1\ufeff2"])
def test_key_invisible_control_is_pending(key):
    result = normalize_key(raw(key), KEY)
    assert result.state is CellState.INVALID and result.source.text == key
    assert result.reason == "chave_com_controle_invisivel"
