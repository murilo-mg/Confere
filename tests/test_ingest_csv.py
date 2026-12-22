from pathlib import Path

import pytest

from confere.config import Limits
from confere.domain.contracts import CsvDialect, Profile, RawKind
from confere.ingest.csv_reader import CsvTable
from confere.ingest.model import IngestError
from confere.ingest.pipeline import inspect_path, open_pair, prepare_pair
from confere.ingest.source import snapshot, verify_original

ROOT = Path(__file__).resolve().parents[1]
DIALECT = CsvDialect()


def profile() -> Profile:
    return Profile.model_validate_json((ROOT / "examples/pedidos_notas/profile.json").read_bytes())


def test_csv_multiline_blank_and_coordinates(tmp_path: Path) -> None:
    path = tmp_path / "test.csv"
    path.write_bytes(b'Pedido;Valor previsto;Nota\r\n"00\r\n01";12,50;"a;""b"""\r\n\r\n002;0;\r\n')
    table = CsvTable(path.read_bytes(), DIALECT, Limits())
    rows = list(table.rows(None))
    assert [row.number for row in rows] == [1, 2, 3, 4]
    assert (rows[1].line_start, rows[1].line_end) == (2, 3)
    assert rows[1].cells[1].text == "00\r\n01"
    assert rows[1].cells[3].text == 'a;"b"'
    assert rows[2].width == 0
    assert rows[3].cells[3].kind is RawKind.BLANK
    p = profile()
    original = ROOT / "examples/pedidos_notas/notas.csv"
    with open_pair(p, path, original) as (left, right):
        records = list(left.rows())
        list(right.rows())
    assert records[0].key is None
    assert records[0].keys[0].reason == "chave_com_controle_invisivel"
    assert records[0].raw[0].text == "00\r\n01"
    assert records[1].key is None
    assert records[2].fields[0][1].normalized == "0"
    assert records[1].record.line_start == 4


@pytest.mark.parametrize(
    ("content", "dialect", "expected"),
    [
        (b"\xef\xbb\xbfA;B\n", CsvDialect(encoding="utf-8-sig"), "A"),
        ("Ação;B\n".encode("cp1252"), CsvDialect(encoding="cp1252"), "Ação"),
        (b"A,B\n", CsvDialect(delimiter=","), "A"),
        (b"A\tB\n", CsvDialect(delimiter="\t"), "A"),
        (b"=1+1;B\n", DIALECT, "=1+1"),
    ],
)
def test_csv_dialects(content, dialect, expected) -> None:
    row = next(CsvTable(content, dialect, Limits()).rows(None))
    assert row.cells[1].text == expected
    assert row.cells[1].kind is RawKind.TEXT


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (b"\xef\xbb\xbfA;B\n", "csv_bom"),
        (b"A;\xff\n", "csv_encoding"),
        (b'A;b"c\n', "csv_quote"),
        (b'A;"b"x\n', "csv_quote"),
        (b'A;"b\n', "csv_quote"),
        (b"A;\x00\n", "csv_control"),
        (b"A;" + b"a" * 32_768 + b"\n", "cell_limit"),
        (b"\xef\xbb\xbf", "csv_bom"),
    ],
)
def test_bad_csv(content: bytes, code: str) -> None:
    with pytest.raises(IngestError, match=code):
        CsvTable(content, DIALECT, Limits())


def test_csv_width_scan_and_selection_limits(tmp_path: Path) -> None:
    with pytest.raises(IngestError, match="scan_limit"):
        CsvTable(b"a;b;c\n", DIALECT, Limits(max_scan_columns=2))
    with pytest.raises(IngestError, match="scan_limit"):
        CsvTable(b"a;b\nc;d\n", DIALECT, Limits(max_scan_rows=1))
    with pytest.raises(IngestError, match="scan_limit"):
        CsvTable(b"a;b\nc;d\n", DIALECT, Limits(max_scan_cells=3))
    path = tmp_path / "left.csv"
    path.write_text("Pedido;Valor previsto;Nota\n001;13\n", encoding="utf-8")
    with pytest.raises(IngestError, match="csv_width"):
        prepare_pair(profile(), path, ROOT / "examples/pedidos_notas/notas.csv")
    path.write_text("Pedido;Valor previsto;Nota\n001;13;\n", encoding="utf-8")
    with pytest.raises(IngestError, match="region_limit"):
        prepare_pair(
            profile(),
            path,
            ROOT / "examples/pedidos_notas/notas.csv",
            limits=Limits(max_cells_per_run=2),
        )


@pytest.mark.parametrize(
    "header", ["Mudou;Valor previsto;Nota", "Pedido;;Nota", "Pedido;Valor previsto"]
)
def test_header_or_region_mismatch(tmp_path: Path, header: str) -> None:
    path = tmp_path / "left.csv"
    path.write_text(header + "\n001;13;\n", encoding="utf-8")
    with pytest.raises(IngestError, match="header|region"):
        prepare_pair(profile(), path, ROOT / "examples/pedidos_notas/notas.csv")


def test_inspect_redacts_values_and_limits_preview(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_text("SEGREDO;" + "x" * 250 + "\n", encoding="utf-8")
    result = inspect_path(path, dialect=DIALECT)
    assert "SEGREDO" not in str(result)
    result = inspect_path(path, dialect=DIALECT, show_values=True)
    assert result["preview"][0]["cells"][0]["text"] == "SEGREDO"
    assert result["preview"][0]["cells"][1]["truncated"]
    with pytest.raises(IngestError, match="preview_limit"):
        inspect_path(path, dialect=DIALECT, preview=21)
    with pytest.raises(IngestError, match="csv_dialect"):
        inspect_path(path)


def test_original_changes_and_incomplete_read(tmp_path: Path) -> None:
    path = tmp_path / "source.csv"
    path.write_text("Pedido;Valor previsto;Nota\n001;13;\n", encoding="utf-8")
    item = snapshot(path, "a", Limits())
    verify_original(item, Limits())
    path.write_text("Pedido;Valor previsto;Nota\n001;14;\n", encoding="utf-8")
    with pytest.raises(IngestError, match="source_changed"):
        verify_original(item, Limits())
    with pytest.raises(IngestError, match="incomplete_read"):
        with open_pair(profile(), path, ROOT / "examples/pedidos_notas/notas.csv") as (left, right):
            list(left.rows())
    with pytest.raises(IngestError, match="source_changed"):
        with open_pair(profile(), path, ROOT / "examples/pedidos_notas/notas.csv") as (left, right):
            list(left.rows())
            list(right.rows())
            path.write_text("Pedido;Valor previsto;Nota\n001;15;\n", encoding="utf-8")


def test_source_guards(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_bytes(b"a;b\n")
    with pytest.raises(IngestError, match="file_limit"):
        snapshot(path, "a", Limits(max_file_bytes=2))
    link = tmp_path / "symlink.csv"
    link.symlink_to(path)
    with pytest.raises(IngestError, match="source_io"):
        snapshot(link, "a", Limits())
    with pytest.raises(IngestError, match="source_io"):
        snapshot(tmp_path / "not-found.csv", "a", Limits())
    with pytest.raises(IngestError, match="unsupported_format"):
        snapshot(tmp_path / "doc.pdf", "a", Limits())
    path.write_bytes(b"PK\x03\x04")
    with pytest.raises(IngestError, match="format_mismatch"):
        snapshot(path, "a", Limits())
    path.write_bytes(b"")
    with pytest.raises(IngestError, match="empty_file"):
        snapshot(path, "a", Limits())


def test_csv_writer_round_trip_property() -> None:
    import csv
    import io

    from hypothesis import given
    from hypothesis import strategies as st

    @given(st.lists(st.text(alphabet='abc;"\r\n 012é', max_size=25), min_size=1, max_size=10))
    def check(fields):
        stream = io.StringIO(newline="")
        csv.writer(stream, delimiter=";", lineterminator="\r\n").writerow(fields)
        row = next(CsvTable(stream.getvalue().encode(), DIALECT, Limits()).rows(None))
        assert [row.cells[i].text for i in range(1, len(fields) + 1)] == fields

    check()


def test_budget_mapped_values_and_characters():
    root = ROOT / "examples/pedidos_notas"
    for limits in (Limits(max_mapped_values_per_run=2), Limits(max_mapped_chars_per_run=2)):
        with pytest.raises(IngestError, match="mapping_limit"):
            prepare_pair(profile(), root / "pedidos.csv", root / "notas.csv", limits=limits)


def test_region_is_single_pass():
    root = ROOT / "examples/pedidos_notas"
    with open_pair(profile(), root / "pedidos.csv", root / "notas.csv") as (left, right):
        list(left.rows())
        with pytest.raises(IngestError, match="region_consumed"):
            list(left.rows())
        list(right.rows())


def test_fifo_rejected_without_waiting(tmp_path):
    import os

    path = tmp_path / "fifo.csv"
    os.mkfifo(path)
    with pytest.raises(IngestError, match="source_type"):
        snapshot(path, "a", Limits())


def test_decoded_csv_char_limit(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("AB;CD\nEF;GH\n")
    with pytest.raises(IngestError, match="decoded_limit"):
        inspect_path(path, dialect=DIALECT, limits=Limits(max_decoded_chars_per_file=7))
