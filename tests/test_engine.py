import json
from collections import Counter
from decimal import Decimal, localcontext
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from confere import engine
from confere.domain.contracts import CheckStatus, Manifest, Profile, Status
from confere.engine import compare_pair
from confere.ingest.model import IngestError
from scripts.generate_xlsx_examples import generate

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def xlsx_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("xlsx_engine")
    generate(out)
    return out


@pytest.mark.parametrize(
    "case,a,b", [("pedidos_notas", "pedidos", "notas"), ("estoque", "contagem", "sistema")]
)
@pytest.mark.parametrize("fmt_a,fmt_b", [("csv", "csv"), ("xlsx", "xlsx"), ("csv", "xlsx")])
def test_independent_golden(case, a, b, fmt_a, fmt_b, xlsx_dir):
    folder = ROOT / "examples" / case
    profile = json.loads((folder / "profile.json").read_text())
    xlsx_profile = json.loads((xlsx_dir / f"{case}_profile.json").read_text())
    for side, fmt in (("left", fmt_a), ("right", fmt_b)):
        if fmt == "xlsx":
            profile[side] = xlsx_profile[side]
    paths = [
        folder / f"{name}.csv" if fmt == "csv" else xlsx_dir / f"{case}_{name}.xlsx"
        for name, fmt in ((a, fmt_a), (b, fmt_b))
    ]
    comparison = compare_pair(Profile.model_validate_json(json.dumps(profile)), *paths)
    manifest = comparison.manifest
    expected = json.loads((folder / "expected.json").read_text())
    assert manifest.input_rows_left == expected["input_rows_left"]
    assert manifest.input_rows_right == expected["input_rows_right"]
    assert len(manifest.results) == len(expected["groups"])
    for result, gold in zip(manifest.results, expected["groups"], strict=True):
        assert list(result.key) == gold["key"]
        assert result.status == gold["status"]
        assert [r.row for r in result.left] == [
            row + (2 if fmt_a == "xlsx" else 0) for row in gold["left_rows"]
        ]
        assert [r.row for r in result.right] == [
            row + (2 if fmt_b == "xlsx" else 0) for row in gold["right_rows"]
        ]
        if "difference" in gold:
            assert result.checks[0].difference == Decimal(gold["difference"])
        if "difference_days" in gold:
            assert result.checks[1].difference_days == gold["difference_days"]
        assert len(set(result.evidence)) == len(result.evidence)
        assert {(cell.record, cell.column) for cell in result.evidence} >= {
            (row, getattr(mapping, side).index)
            for side in ("left", "right")
            for row in getattr(result, side)
            for mapping in manifest.profile.keys
        }
    totals = comparison.summary(show_totals=True)["decimal_totals"][
        manifest.profile.comparisons[0].rule_id
    ]
    for key in ("left", "right", "difference"):
        assert Decimal(totals[key]) == Decimal(expected["valid_pair_totals"][key])
    assert totals["included_pairs"] == expected["valid_pair_totals"]["pairs"]
    assert "decimal_totals" not in comparison.summary()
    assert Manifest.model_validate_json(comparison.payload) == manifest


def _profile(*, composite=False, multiple=False, trim=False, tolerance="0.01"):
    keys = [
        {
            "left": {"index": 1, "header": "ID"},
            "right": {"index": 1, "header": "ID"},
            "trim": trim,
            "casefold": trim,
        }
    ]
    if composite:
        keys.append(
            {"left": {"index": 3, "header": "Extra"}, "right": {"index": 3, "header": "Extra"}}
        )
    rules = [
        {
            "rule_id": "v",
            "kind": "decimal",
            "absolute_tolerance": tolerance,
            "decimal_locale": "en-US",
            "left": {"index": 2, "header": "Value"},
            "right": {"index": 2, "header": "Value"},
        }
    ]
    if multiple:
        rules.extend(
            [
                {
                    "rule_id": "text",
                    "kind": "text",
                    "left": {"index": 3, "header": "Extra"},
                    "right": {"index": 3, "header": "Extra"},
                },
                {
                    "rule_id": "date",
                    "kind": "date",
                    "tolerance_days": 1,
                    "date_format": "%Y-%m-%d",
                    "left": {"index": 4, "header": "Date"},
                    "right": {"index": 4, "header": "Date"},
                },
                {
                    "rule_id": "v2",
                    "kind": "decimal",
                    "absolute_tolerance": tolerance,
                    "decimal_locale": "en-US",
                    "left": {"index": 2, "header": "Value"},
                    "right": {"index": 2, "header": "Value"},
                },
            ]
        )
    layout = {"format": "csv", "last_column": 4, "csv": {}}
    return Profile.model_validate_json(
        json.dumps(
            {
                "profile_id": "test",
                "name": "Sintético",
                "left": layout,
                "right": layout,
                "keys": keys,
                "comparisons": rules,
            }
        )
    )


def _files(folder, a, b):
    paths = folder / "a.csv", folder / "b.csv"
    for path, rows in zip(paths, (a, b), strict=True):
        path.write_text("ID;Value;Extra;Date\n" + "".join(";".join(row) + "\n" for row in rows))
    return paths


def _rows(pairs):
    return [(key, value, "x", "2024-02-29") for key, value in pairs]


def test_empty_and_unmatched_pending(tmp_path):
    a, b = _files(tmp_path, [], [])
    c = compare_pair(_profile(), a, b)
    assert not c.manifest.results
    assert c.summary(show_totals=True)["decimal_totals"]["v"]["difference"] == "0"
    a, b = _files(tmp_path, _rows([("A", "bad")]), [])
    assert compare_pair(_profile(), a, b).manifest.results[0].status is Status.ONLY_LEFT


@pytest.mark.parametrize("a_count,b_count", [(2, 0), (0, 2), (1, 3), (3, 1), (2, 3), (150, 150)])
def test_duplicate_cardinalities(tmp_path, a_count, b_count):
    a, b = _files(tmp_path, _rows([("A", "1")] * a_count), _rows([("A", "1")] * b_count))
    [result] = compare_pair(_profile(), a, b).manifest.results
    assert result.status is Status.DUPLICATE
    assert (len(result.left), len(result.right)) == (a_count, b_count)
    assert len(result.evidence) == a_count + b_count
    assert not result.checks


def test_invalid_keys_do_not_match_and_normalized_collision(tmp_path):
    a, b = _files(
        tmp_path,
        _rows([("", "1"), (" A ", "1"), ("a", "2"), ("\u200b", "1")]),
        _rows([("", "1"), ("A", "1")]),
    )
    results = compare_pair(_profile(trim=True), a, b).manifest.results
    assert results[0].key == ("a",)
    assert results[0].status is Status.DUPLICATE
    assert [result.status for result in results[1:]] == [Status.INVALID] * 3
    assert all(len(result.left) + len(result.right) == 1 for result in results[1:])
    assert "ausente" in results[1].reason and "invisivel" in results[2].reason


def test_composite_key_no_concatenation(tmp_path):
    a, b = _files(
        tmp_path,
        [("12", "1", "3", ""), ("1", "1", "23", ""), ("X", "1", "", "")],
        [("12", "1", "3", ""), ("1", "1", "23", ""), ("X", "1", "", "")],
    )
    results = compare_pair(_profile(composite=True), a, b).manifest.results
    assert [r.key for r in results] == [("1", "23"), ("12", "3"), None, None]
    assert [r.status for r in results] == [
        Status.MATCHED,
        Status.MATCHED,
        Status.INVALID,
        Status.INVALID,
    ]


@pytest.mark.parametrize(
    "a,b,status,delta",
    [
        ("1", "1.01", Status.MATCHED, "0.01"),
        ("1", "0.99", Status.MATCHED, "-0.01"),
        ("1", "1.01000001", Status.DIVERGENT, "0.01000001"),
        (
            "-9999999999999999.99999999",
            "9999999999999999.99999999",
            Status.DIVERGENT,
            "19999999999999999.99999998",
        ),
        ("0.00", "-0.00", Status.MATCHED, "0.00"),
    ],
)
def test_decimal_boundaries(tmp_path, a, b, status, delta):
    left, right = _files(tmp_path, _rows([("A", a)]), _rows([("A", b)]))
    with localcontext() as context:
        context.prec = 2
        result = compare_pair(_profile(), left, right)
        assert result.summary(show_totals=True)["decimal_totals"]["v"]["difference"] == delta
    [group] = result.manifest.results
    assert group.status is status and group.checks[0].difference == Decimal(delta)
    if Decimal(delta).is_zero():
        assert not group.checks[0].difference.is_signed()


def test_mixed_pending_check_and_evidence_dedup(tmp_path):
    a, b = _files(
        tmp_path,
        [("K", "1", "AAA", "2024-02-29"), ("L", "2", "x", "2024-02-29")],
        [("K", "2", "BBB", "bad"), ("L", "2", "x", "2024-03-01")],
    )
    c = compare_pair(_profile(multiple=True), a, b)
    first, second = c.manifest.results
    assert first.status is Status.INVALID
    assert [check.status for check in first.checks] == [
        CheckStatus.DIVERGENT,
        CheckStatus.DIVERGENT,
        CheckStatus.INVALID,
        CheckStatus.DIVERGENT,
    ]
    assert first.checks[2].value_right is None
    assert first.checks[2].value_left == "2024-02-29"
    assert first.checks[2].difference_days is None
    assert len(first.evidence) == 8
    assert second.status is Status.MATCHED and second.checks[2].difference_days == 1
    summary = c.summary(show_totals=True)
    assert summary["decimal_totals"]["v"]["left"] == "2"
    assert summary["decimal_totals"]["v"]["excluded_invalid_pairs"] == 1
    assert summary["checks_by_rule"]["v"]["divergent"] == 1
    assert all(key not in json.dumps(c.summary()) for key in ["AAA", "BBB", "2024-02-29"])


def test_xlsx_formula_not_confirmed(tmp_path):
    import xlsxwriter

    profile = _profile().model_dump(mode="json")
    profile["right"].update(format="xlsx", csv=None, sheet="Dados")
    a, _ = _files(tmp_path, _rows([("K", "1")]), [])
    b = tmp_path / "b.xlsx"
    with xlsxwriter.Workbook(b) as book:
        sheet = book.add_worksheet("Dados")
        sheet.write_row(0, 0, ["ID", "Value", "Extra", "Date"])
        sheet.write_row(1, 0, ["K", 1, "x", "2024-02-29"])
        sheet.write_formula(1, 1, "=1", None, 1)
    [result] = compare_pair(Profile.model_validate_json(json.dumps(profile)), a, b).manifest.results
    assert result.status is Status.INVALID
    assert "formula" in result.checks[0].reason
    assert result.checks[0].value_right is None


def test_limits_and_determinism(tmp_path, monkeypatch):
    a, b = _files(tmp_path, _rows([("A", "1")]), _rows([("A", "2")]))
    x = compare_pair(_profile(), a, b, run_id="fixed")
    assert x.payload == compare_pair(_profile(), a, b, run_id="fixed").payload
    assert (
        x.payload
        == compare_pair(_profile(), a, b, run_id="fixed", byte_limit=len(x.payload)).payload
    )
    with pytest.raises(IngestError, match="manifest_limit"):
        compare_pair(_profile(), a, b, run_id="fixed", byte_limit=len(x.payload) - 1)
    with pytest.raises(IngestError, match="manifest_limit"):
        compare_pair(_profile(), a, b, byte_limit=1)
    with pytest.raises(ValueError):
        compare_pair(_profile(), a, b, byte_limit=0)
    monkeypatch.setattr(engine, "MAX_COMPARE_VALUES", 3)
    with pytest.raises(IngestError, match="compare_limit"):
        compare_pair(_profile(), a, b)


def test_source_mutation_fails_before_return(tmp_path, monkeypatch):
    a, b = _files(tmp_path, _rows([("A", "1")]), _rows([("A", "2")]))
    original = engine._result

    def mutate(*args, **kwargs):
        result = original(*args, **kwargs)
        a.write_text("ID;Value;Extra;Date\nA;5;x;2024-02-29\n")
        return result

    monkeypatch.setattr(engine, "_result", mutate)
    with pytest.raises(IngestError, match="source_changed"):
        compare_pair(_profile(), a, b)


def test_tampered_manifest_cannot_drop_or_duplicate_records(tmp_path):
    a, b = _files(tmp_path, _rows([("A", "1"), ("B", "2")]), _rows([("A", "2")]))
    c = compare_pair(_profile(), a, b)
    data = json.loads(c.payload)
    data["results"].pop()
    with pytest.raises(ValidationError):
        Manifest.model_validate_json(json.dumps(data))


# Oráculo independente por varredura simples (não usa o índice nem Decimal do motor).
@settings(max_examples=55, deadline=None, database=None)
@given(
    st.lists(
        st.tuples(st.sampled_from(["", "A", "B", "C"]), st.sampled_from(["0", "1", "2", "x"])),
        max_size=8,
    ),
    st.lists(
        st.tuples(st.sampled_from(["", "A", "B", "C"]), st.sampled_from(["0", "1", "2", "x"])),
        max_size=8,
    ),
)
def test_oracle_and_metamorphic_properties(a, b):
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        left, right = _files(path, _rows(a), _rows(b))
        c = compare_pair(_profile(), left, right)

        def oracle(a, b):
            groups = Counter()
            for k in ("A", "B", "C"):
                x = [v for key, v in a if key == k]
                y = [v for key, v in b if key == k]
                if not x and not y:
                    continue
                if len(x) > 1 or len(y) > 1:
                    status = "duplicate"
                elif not x:
                    status = "only_right"
                elif not y:
                    status = "only_left"
                elif x[0] == "x" or y[0] == "x":
                    status = "invalid"
                elif int(x[0]) == int(y[0]):
                    status = "matched"
                else:
                    status = "divergent"
                groups[(k, status)] += 1
            groups[(None, "invalid")] = sum(k == "" for k, v in a + b)
            return +groups

        def observed(manifest):
            return Counter((r.key[0] if r.key else None, r.status.value) for r in manifest.results)

        assert observed(c.manifest) == oracle(a, b)
        assert sum(len(r.left) for r in c.manifest.results) == len(a)
        assert sum(len(r.right) for r in c.manifest.results) == len(b)
        left, right = _files(path, _rows(list(reversed(a))), _rows(list(reversed(b))))
        assert observed(compare_pair(_profile(), left, right).manifest) == observed(c.manifest)
        left, right = _files(path, _rows(b), _rows(a))
        swapped = compare_pair(_profile(), left, right)
        assert observed(swapped.manifest) == oracle(b, a)
        orig = c.summary(show_totals=True)["decimal_totals"]["v"]
        rev = swapped.summary(show_totals=True)["decimal_totals"]["v"]
        assert Decimal(orig["difference"]) == -Decimal(rev["difference"])
        assert orig["included_pairs"] == rev["included_pairs"]


def test_utf8_manifest_byte_budget_and_redacted_repr(tmp_path):
    left, right = _files(
        tmp_path,
        [("CHAVE-PRIVADA", "1", "漢字🙂", "2024-02-29")],
        [("CHAVE-PRIVADA", "1", "漢字🙂", "2024-02-29")],
    )
    profile = _profile(multiple=True)
    result = compare_pair(profile, left, right, run_id="fixed")
    assert "CHAVE-PRIVADA" not in repr(result)
    assert "漢字🙂".encode() in result.payload
    assert len(result.payload) > len(result.payload.decode())
    assert (
        compare_pair(profile, left, right, run_id="fixed", byte_limit=len(result.payload)).payload
        == result.payload
    )
    with pytest.raises(IngestError, match="manifest_limit"):
        compare_pair(profile, left, right, run_id="fixed", byte_limit=len(result.payload) - 1)


def test_row_budget_refuses_before_index(tmp_path, monkeypatch):
    a, b = _files(tmp_path, _rows([("A", "1")]), _rows([("A", "1")]))
    monkeypatch.setattr(engine, "MAX_COMPARE_ROWS", 1)

    def unexpected(*args):
        pytest.fail("índice não deve ser construído acima do limite")

    monkeypatch.setattr(engine, "_index", unexpected)
    with pytest.raises(IngestError, match="compare_limit"):
        compare_pair(_profile(), a, b)
