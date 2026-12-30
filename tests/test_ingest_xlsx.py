import hashlib
import io
import warnings
import zipfile
from pathlib import Path

import pytest
import xlsxwriter
from openpyxl import Workbook
from openpyxl.utils.datetime import CALENDAR_MAC_1904

from confere.config import Limits
from confere.domain.contracts import Profile, RawKind
from confere.ingest.model import IngestError
from confere.ingest.pipeline import inspect_path, open_pair, prepare_pair
from confere.ingest.xlsx_reader import XlsxBook

ROOT = Path(__file__).resolve().parents[1]
SHEET = "xl/worksheets/sheet1.xml"


def profile(*, last=None) -> Profile:
    source = (ROOT / "examples/pedidos_notas/profile.json").read_text()
    import json

    p = json.loads(source)
    for side in ("left", "right"):
        layout = p[side]
        layout.pop("csv")
        layout.update(format="xlsx", sheet="Dados", last_data_row=last)
    p["keys"][0]["right"]["header"] = "Pedido"
    p["comparisons"][0]["right"]["header"] = "Valor previsto"
    return Profile.model_validate_json(json.dumps(p))


@pytest.fixture
def workbook(tmp_path):
    p = tmp_path / "book.xlsx"
    with xlsxwriter.Workbook(p, {"strings_to_formulas": False, "strings_to_urls": False}) as book:
        sheet = book.add_worksheet("Dados")
        sheet.write_row(0, 0, ["Pedido", "Valor previsto", "Nota"])
        sheet.write_string(1, 0, "0001")
        sheet.write_number(1, 1, 1.25)
        sheet.write_formula(1, 2, "=1+1", None, 999)
        # linha 3 inexistente, linha 4 com chave numérica formatada.
        sheet.write_number(3, 0, 2, book.add_format({"num_format": "0000"}))
        sheet.write_number(3, 1, 0)
        sheet.write_string(3, 2, "texto")
    return p


def rewrite(path: Path, changes=None, extra=None, remove=()) -> bytes:
    changes = changes or {}
    out = io.BytesIO()
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            if info.filename not in remove:
                data = source.read(info)
                if info.filename in changes:
                    data = changes[info.filename](data)
                target.writestr(info.filename, data)
        for name, data in extra or []:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                target.writestr(name, data)
    return out.getvalue()


def test_xlsx_coordinates_numeric_key_formula_and_original(workbook):
    before = hashlib.sha256(workbook.read_bytes()).hexdigest()
    with open_pair(profile(), workbook, workbook) as (left, right):
        rows = list(left.rows())
        list(right.rows())
    assert rows[0].record.row == 2 and rows[0].record.sheet == "Dados"
    assert rows[0].key == ("0001",)
    assert rows[0].fields[0][1].normalized == "1.25"
    assert rows[0].raw[1].stored_value == "1.25"
    assert rows[0].raw[2].kind is RawKind.FORMULA and rows[0].raw[2].text == "=1+1"
    assert rows[1].record.row == 3 and rows[1].key is None
    assert rows[2].key is None and rows[2].keys[0].reason == "chave_deve_ser_texto"
    assert rows[2].raw[0].number_format == "0000"
    assert rows[2].fields[0][1].normalized == "0"
    assert hashlib.sha256(workbook.read_bytes()).hexdigest() == before
    # Explicit last row can lie inside a sparse gap.
    result = prepare_pair(profile(last=3), workbook, workbook)
    assert result["left"]["input_rows"] == 2 and result["left"]["rows_pending"] == 1


def test_wrong_dimension_ignored_and_preview(workbook):
    data = rewrite(workbook, {SHEET: lambda b: b.replace(b"A1:C4", b"A1:A1")})
    workbook.write_bytes(data)
    report = inspect_path(workbook, sheet="Dados", show_values=True)
    assert report["sheets"][0]["last_row"] == 4
    assert report["preview"][1]["cells"][0]["text"] == "0001"


def test_raw_decimal_lexeme_not_float(workbook):
    data = rewrite(
        workbook, {SHEET: lambda b: b.replace(b"<v>1.25</v>", b"<v>1234567890123456.12345678</v>")}
    )
    workbook.write_bytes(data)
    result = prepare_pair(profile(), workbook, workbook, show_values=True)
    assert result["left"]["preview"][0]["values"][1]["normalized"] == "1234567890123456.12345678"


def test_openpyxl_inline_date_duration_and_epoch(tmp_path):
    p = tmp_path / "dates.xlsx"
    b = Workbook()
    s = b.active
    s.title = "Dados"
    s.append(["Pedido", "Valor previsto", "Nota"])
    s.append(["001", 60, "d"])
    s["B2"].number_format = "yyyy-mm-dd"
    s.append(["002", 61, "d"])
    s["B3"].number_format = "yyyy-mm-dd"
    s.append(["003", 61.5, "d"])
    s["B4"].number_format = "yyyy-mm-dd"
    s.append(["004", 1.5, "d"])
    s["B5"].number_format = "[h]:mm:ss"
    s.append(["005", True, "d"])
    s.append(["006", "#DIV/0!", "d"])
    s.append(["007", "003", "d"])
    b.save(p)
    book = XlsxBook(p.read_bytes(), Limits())
    try:
        rows = list(book.rows("Dados"))
        assert rows[1].cells[2].kind is RawKind.ERROR
        assert rows[2].cells[2].text == "1900-03-01"
        assert rows[3].cells[2].kind is RawKind.DATETIME
        assert rows[4].cells[2].kind is RawKind.DURATION
        assert rows[5].cells[2].kind is RawKind.BOOLEAN
        assert rows[6].cells[2].kind is RawKind.ERROR
        assert rows[7].cells[2].text == "003"
    finally:
        book.close()
    b.epoch = CALENDAR_MAC_1904
    b.save(p)
    book = XlsxBook(p.read_bytes(), Limits())
    try:
        assert list(book.rows("Dados"))[1].cells[2].text == "1904-03-01"
    finally:
        book.close()


def test_merged_selection_and_hidden(tmp_path):
    p = tmp_path / "merge.xlsx"
    b = Workbook()
    s = b.active
    s.title = "Dados"
    s.append(["Pedido", "Valor previsto", "Nota"])
    s.append(["001", 10, "a"])
    s.merge_cells("B2:C2")
    b.save(p)
    with pytest.raises(IngestError, match="merged_region"):
        prepare_pair(profile(), p, p)
    b.create_sheet("Visivel")
    s.sheet_state = "hidden"
    b.save(p)
    with pytest.raises(IngestError, match="sheet_hidden"):
        inspect_path(p, sheet="Dados")


@pytest.mark.parametrize(
    ("part", "old", "new", "code"),
    [
        (SHEET, b'r="A2"', b'r="A1048577"', "xlsx_coordinate"),
        (SHEET, b'r="B2"', b'r="A2"', "xlsx_coordinate"),
        (SHEET, b'r="4"', b'r="100001"', "xlsx_coordinate"),
        (SHEET, b"<f>1+1</f>", b'<f t="array" ref="C2:C4">1+1</f>', "xlsx_formula"),
        (SHEET, b"<v>1.25</v>", b"<v>NaN</v>", "xlsx_number"),
        (SHEET, b"<v>1.25</v>", b"<v>1E+999</v>", "xlsx_number"),
        (SHEET, b"<v>1.25</v>", b"<v>" + b"a" * 32768 + b"</v>", "cell_limit"),
        (
            "xl/_rels/workbook.xml.rels",
            b'Target="worksheets/sheet1.xml"',
            b'Target="https://evil.invalid/a" TargetMode="External"',
            "xlsx_relationship",
        ),
        (
            "[Content_Types].xml",
            b"spreadsheetml.sheet.main+xml",
            b"ms-excel.sheet.macroEnabled.main+xml",
            "xlsx_type",
        ),
        ("xl/sharedStrings.xml", b"<sst ", b'<!DOCTYPE sst [<!ENTITY x "boom">]><sst ', "xlsx_xml"),
        ("xl/workbook.xml", b"</workbook>", b"<evil></workbook>", "xlsx_xml"),
        ("xl/styles.xml", b'numFmtId="0"', b'numFmtId="99999"', "xlsx_style"),
    ],
)
def test_malformed_xml_parts(workbook, part, old, new, code):
    def replace(data):
        assert old in data
        return data.replace(old, new, 1)

    workbook.write_bytes(rewrite(workbook, {part: replace}))
    with pytest.raises(IngestError, match=code):
        inspect_path(workbook)


@pytest.mark.parametrize(
    "part", ["../evil.xml", "xl/vbaProject.bin", "xl/externalLinks/externalLink1.xml"]
)
def test_unsupported_parts(workbook, part):
    workbook.write_bytes(rewrite(workbook, extra=[(part, b"<x/>")]))
    with pytest.raises(IngestError, match="xlsx_unsupported_part"):
        inspect_path(workbook)


def test_zip_duplicate_limits_and_truncation(workbook):
    original = workbook.read_bytes()
    for limits, code in (
        (Limits(max_zip_entries=1), "zip_limit"),
        (Limits(max_zip_uncompressed_bytes=50), "zip_limit"),
        (Limits(max_xml_part_bytes=50), "zip_limit"),
        (Limits(max_xml_elements=5), "xml_limit"),
        (Limits(max_scan_columns=1), "xlsx_coordinate"),
        (Limits(max_scan_cells=1), "xml_limit|scan_limit"),
    ):
        with pytest.raises(IngestError, match=code):
            inspect_path(workbook, limits=limits)
    workbook.write_bytes(rewrite(workbook, extra=[(SHEET, b"<x/>")]))
    with pytest.raises(IngestError, match="zip_entry"):
        inspect_path(workbook)
    workbook.write_bytes(original[:-20])
    with pytest.raises(IngestError, match="xlsx_package"):
        inspect_path(workbook)


def test_inline_blank_and_iso_date(tmp_path):
    from datetime import date, datetime

    p = tmp_path / "iso.xlsx"
    b = Workbook(iso_dates=True)
    s = b.active
    s.title = "Dados"
    s.append(["Pedido", "Valor previsto", "Nota"])
    s.append(["001", date(2026, 12, 22), ""])
    s.append(["002", datetime(2026, 12, 22, 10), "text"])
    s.append(["003", "=1+1", "d"])
    b.save(p)
    book = XlsxBook(p.read_bytes(), Limits())
    try:
        rows = list(book.rows("Dados"))
        assert rows[1].cells[2].kind is RawKind.DATE
        assert rows[1].cells[2].text == "2026-12-22"
        assert rows[1].cells[3].kind is RawKind.BLANK
        assert rows[2].cells[2].kind is RawKind.DATETIME
        assert rows[3].cells[2].kind is RawKind.FORMULA
    finally:
        book.close()


@pytest.mark.parametrize(
    ("part", "old", "new", "code"),
    [
        (SHEET, b't="s"><v>3</v>', b't="s"><v>999</v>', "xlsx_metadata"),
        (SHEET, b'<c r="B2">', b'<c r="B2" s="999">', "xlsx_metadata"),
        (SHEET, b"<v>1.25</v>", b"<v><x/></v>", "xlsx_cell"),
        (SHEET, b'<c r="B2">', b'<c r="B2" cm="1">', "xlsx_cell"),
        ("xl/sharedStrings.xml", b"<t>0001</t>", b"<t>00</t><t>01</t>", "xlsx_text"),
        (
            "xl/workbook.xml",
            b"</workbook>",
            b'<workbookPr date1904="1"/></workbook>',
            "xlsx_metadata",
        ),
        (
            SHEET,
            b"<sheetData>",
            b'<cols><col min="1" max="1" style="1"/></cols><sheetData>',
            "xlsx_style",
        ),
        (SHEET, b'<row r="2"', b'<row s="1" r="2"', "xlsx_style"),
    ],
)
def test_other_bad_structures(workbook, part, old, new, code):
    def replace(data):
        assert old in data
        return data.replace(old, new, 1)

    workbook.write_bytes(rewrite(workbook, {part: replace}))
    with pytest.raises(IngestError, match=code):
        inspect_path(workbook)


def test_xml_depth_and_unsafe_escape(workbook):
    def depth(data):
        return data.replace(b"</si>", b"<x>" * 70 + b"</x>" * 70 + b"</si>", 1)

    bad = rewrite(workbook, {"xl/sharedStrings.xml": depth})
    p = workbook.with_name("bad.xlsx")
    p.write_bytes(bad)
    with pytest.raises(IngestError, match="xml_limit"):
        inspect_path(p)
    p.write_bytes(
        rewrite(workbook, {"xl/sharedStrings.xml": lambda b: b.replace(b"0001", b"_x0000_")})
    )
    with pytest.raises(IngestError, match="xlsx_text"):
        inspect_path(p)


def test_missing_worksheet_and_unsupported_selection(workbook):
    with pytest.raises(IngestError, match="sheet"):
        inspect_path(workbook, sheet="Inexistente")
    with pytest.raises(IngestError, match="xlsx_dialect"):
        from confere.domain.contracts import CsvDialect

        inspect_path(workbook, dialect=CsvDialect())
    with pytest.raises(IngestError, match="region"):
        prepare_pair(profile(last=100), workbook, workbook)


@pytest.mark.parametrize("kind", ["row", "column", "filter", "default"])
def test_visibility_in_selected_region(tmp_path, kind):
    path = tmp_path / "visibility.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = "Dados"
    sheet.append(["Pedido", "Valor previsto", "Nota"])
    sheet.append(["001", 12, "a"])
    if kind == "row":
        sheet.row_dimensions[2].hidden = True
    elif kind == "column":
        sheet.column_dimensions["B"].hidden = True
    elif kind == "filter":
        sheet.auto_filter.ref = "A1:C2"
        sheet.auto_filter.add_filter_column(0, ["001"])
    else:
        sheet.sheet_format.zeroHeight = True
    book.save(path)
    info = inspect_path(path)["sheets"][0]
    attr = {
        "row": "hidden_rows",
        "column": "hidden_column_ranges",
        "filter": "active_filter",
        "default": "default_hidden",
    }[kind]
    assert info[attr]
    with pytest.raises(IngestError, match="visibility_region"):
        prepare_pair(profile(), path, path)


def test_hidden_outside_region_and_empty_filter_are_allowed(tmp_path):
    path = tmp_path / "visible.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = "Dados"
    sheet.append(["Pedido", "Valor previsto", "Nota"])
    sheet.append(["001", 12, "a"])
    sheet.append(["002", 15, "b"])
    sheet.column_dimensions["D"].hidden = True
    sheet.row_dimensions[3].hidden = True
    sheet.auto_filter.ref = "A1:C3"
    book.save(path)
    assert prepare_pair(profile(last=2), path, path)["left"]["rows_ready"] == 1
    with pytest.raises(IngestError, match="visibility_region"):
        prepare_pair(profile(), path, path)


def test_shared_text_reference_amplification(tmp_path):
    path = tmp_path / "repeated.xlsx"
    with xlsxwriter.Workbook(path) as book:
        sheet = book.add_worksheet("Dados")
        for row in range(50):
            sheet.write_string(row, 0, "a" * 500)
    assert path.stat().st_size < 25_000
    with pytest.raises(IngestError, match="decoded_limit"):
        inspect_path(path, limits=Limits(max_decoded_chars_per_file=10_000))


def test_decoded_budget_across_sheets(tmp_path):
    path = tmp_path / "sheets.xlsx"
    with xlsxwriter.Workbook(path) as book:
        for name in ("A", "B"):
            sheet = book.add_worksheet(name)
            sheet.write_string(0, 0, "a" * 100)
    with pytest.raises(IngestError, match="decoded_limit"):
        inspect_path(path, limits=Limits(max_decoded_chars_per_file=150))


def test_orphaned_formula_string_is_not_a_key(workbook):
    workbook.write_bytes(
        rewrite(
            workbook, {SHEET: lambda xml: xml.replace(b't="s"><v>3</v>', b't="str"><v>0001</v>', 1)}
        )
    )
    with open_pair(profile(), workbook, workbook) as (left, right):
        first = list(left.rows())[0]
        list(right.rows())
    assert first.key is None and first.raw[0].kind is RawKind.ERROR


def test_differential_numeric_format_refused(tmp_path):
    from openpyxl.formatting.rule import Rule
    from openpyxl.styles.differential import DifferentialStyle
    from openpyxl.styles.numbers import NumberFormat

    path = tmp_path / "dxf.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = "Dados"
    sheet.append(["Pedido", "Valor previsto", "Nota"])
    sheet.append(["001", 12, "a"])
    rule = Rule(
        type="expression",
        formula=["B2>0"],
        dxf=DifferentialStyle(numFmt=NumberFormat(numFmtId=164, formatCode="0%")),
    )
    sheet.conditional_formatting.add("B2", rule)
    book.save(path)
    with pytest.raises(IngestError, match="xlsx_style"):
        inspect_path(path)


def test_central_directory_count_checked_before_zipfile(workbook, monkeypatch):
    import struct

    data = bytearray(workbook.read_bytes())
    end = data.rfind(b"PK\x05\x06")
    struct.pack_into("<HH", data, end + 8, 1, 1)
    workbook.write_bytes(data)

    def no_parse(*args, **kwargs):
        raise AssertionError("ZipFile não deve ser instanciado")

    monkeypatch.setattr(zipfile, "ZipFile", no_parse)
    with pytest.raises(IngestError, match="xlsx_package"):
        inspect_path(workbook)


def test_bad_visibility_flag(workbook):
    workbook.write_bytes(
        rewrite(
            workbook, {SHEET: lambda b: b.replace(b'<row r="2"', b'<row hidden="maybe" r="2"', 1)}
        )
    )
    with pytest.raises(IngestError, match="xlsx_metadata"):
        inspect_path(workbook)


def test_inert_calc_types_and_custom_general_style(workbook):
    # O Calc declara os três MIME mesmo sem partes de imagem/fonte e grava
    # General como formato customizado no estilo-base.
    def types(data):
        return data.replace(
            b"</Types>",
            (
                b'<Default Extension="fntdata" ContentType="application/x-fontdata"/>'
                b'<Default Extension="jpeg" ContentType="image/jpeg"/>'
                b'<Default Extension="png" ContentType="image/png"/></Types>'
            ),
        )

    def styles(data):
        assert b'<numFmt numFmtId="164"' in data
        data = data.replace(b'<numFmt numFmtId="164"', b'<numFmt numFmtId="165"')
        data = data.replace(b'numFmtId="164"', b'numFmtId="165"')
        data = data.replace(
            b'<numFmts count="1">',
            b'<numFmts count="2"><numFmt numFmtId="164" formatCode="General"/>',
        )
        return data.replace(b'numFmtId="0"', b'numFmtId="164"')

    workbook.write_bytes(rewrite(workbook, {"[Content_Types].xml": types, "xl/styles.xml": styles}))
    value = prepare_pair(profile(), workbook, workbook, show_values=True)
    assert value["left"]["preview"][0]["values"][1]["normalized"] == "1.25"
    workbook.write_bytes(rewrite(workbook, extra=[("xl/media/image1.png", b"not an image")]))
    with pytest.raises(IngestError, match="xlsx_unsupported_part"):
        inspect_path(workbook)


def test_conditional_date_format_does_not_guess_branch(tmp_path):
    path = tmp_path / "conditional_date.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = "Dados"
    sheet.append(["Pedido", "Valor previsto", "Nota"])
    sheet.append(["001", 61, "a"])
    sheet["B2"].number_format = "[>=100]yyyy-mm-dd"
    book.save(path)
    report = inspect_path(path, sheet="Dados", show_values=True)
    assert report["preview"][1]["cells"][1]["kind"] == "error"


REL_MIME = "application/vnd.openxmlformats-package.relationships+xml"
REL_PARTS = ("/_rels/.rels", "/xl/_rels/workbook.xml.rels")


def with_overrides(workbook, entries):
    extra = "".join(
        f'<Override PartName="{name}" ContentType="{mime}"/>' for name, mime in entries
    ).encode()
    return rewrite(
        workbook, {"[Content_Types].xml": lambda b: b.replace(b"</Types>", extra + b"</Types>")}
    )


@pytest.mark.parametrize("parts", [REL_PARTS[:1], REL_PARTS[1:], REL_PARTS])
def test_calc_explicit_relationship_types(workbook, parts):
    expected = prepare_pair(profile(), workbook, workbook, show_values=True)
    workbook.write_bytes(with_overrides(workbook, [(name, REL_MIME) for name in parts]))
    actual = prepare_pair(profile(), workbook, workbook, show_values=True)
    assert actual["right"]["preview"] == expected["right"]["preview"]


@pytest.mark.parametrize(
    "entries",
    [
        [(REL_PARTS[0], "application/xml")],
        [(REL_PARTS[1], "text/plain")],
        [(REL_PARTS[0], REL_MIME)] * 2,
        [("/[Content_Types].xml", REL_MIME)],
        [("/xl/worksheets/_rels/sheet1.xml.rels", REL_MIME)],
    ],
)
def test_invalid_relationship_declarations_still_rejected(workbook, entries):
    workbook.write_bytes(with_overrides(workbook, entries))
    with pytest.raises(IngestError, match="xlsx_type"):
        inspect_path(workbook)


CORE_PACKAGE = (
    b"http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties"
)
CORE_OOXML = CORE_PACKAGE.replace(b"/package/", b"/officedocument/")


@pytest.mark.parametrize("core", [CORE_PACKAGE, CORE_OOXML])
def test_calc_relationship_variants_with_explicit_types(workbook, core):
    before = prepare_pair(profile(), workbook, workbook, show_values=True)
    workbook.write_bytes(with_overrides(workbook, [(name, REL_MIME) for name in REL_PARTS]))

    def calc_rels(data):
        assert data.count(CORE_PACKAGE) == 1
        return data.replace(CORE_PACKAGE, core)

    workbook.write_bytes(rewrite(workbook, {"_rels/.rels": calc_rels}))
    after = prepare_pair(profile(), workbook, workbook, show_values=True)
    for side in ("left", "right"):
        assert after[side]["preview"] == before[side]["preview"]


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        (CORE_PACKAGE, CORE_OOXML + b"-extra"),
        (CORE_PACKAGE, CORE_OOXML.replace(b"officedocument", b"officeDocument")),
        (CORE_PACKAGE, CORE_OOXML.replace(b"http:", b"https:")),
        (CORE_PACKAGE, CORE_OOXML + b'" TargetMode="External'),
        (
            b"http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties",
            CORE_OOXML,
        ),
        (
            b"http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument",
            CORE_OOXML,
        ),
    ],
)
def test_calc_core_relationship_is_exact_and_scoped(workbook, original, replacement):
    def invalid(data):
        assert data.count(original) == 1
        return data.replace(original, replacement)

    workbook.write_bytes(rewrite(workbook, {"_rels/.rels": invalid}))
    with pytest.raises(IngestError, match="xlsx_relationship"):
        inspect_path(workbook)
