"""CSV com dialeto confirmado, sem coerção de tipos."""

import csv
import io
from collections.abc import Iterator

from confere.config import Limits
from confere.domain.contracts import MAX_CELL_TEXT, CsvDialect, RawKind
from confere.ingest.model import Decoded, IngestError, InputRow, SheetInfo


def _checked_lines(text: str, delimiter: str, limits: Limits) -> Iterator[str]:
    # csv.strict não rejeita todas as aspas em campos não delimitados.
    # Validação lexical adicional e limite de colunas antes de csv.reader alocar a lista.
    state = "start"
    columns = 1
    physical = 0
    for line in io.StringIO(text, newline=""):
        physical += 1
        # Uma célula pode ocupar muitas linhas; bytes e linhas físicas são limitados.
        if physical > limits.max_scan_rows * 4:
            raise IngestError("scan_limit", "excesso de linhas físicas CSV")
        body = line.removesuffix("\n").removesuffix("\r")
        for char in body:
            if ord(char) < 32 and char != "\t":
                raise IngestError("csv_control", "caractere de controle no CSV", row=physical)
            if state == "quoted":
                if char == '"':
                    state = "after_quote"
            elif state == "after_quote" and char == '"':
                state = "quoted"
            elif char == delimiter:
                columns += 1
                if columns > limits.max_scan_columns:
                    raise IngestError("scan_limit", "excesso de colunas CSV", row=physical)
                state = "start"
            elif state == "after_quote":
                raise IngestError("csv_quote", "caractere após aspas", row=physical)
            elif char == '"':
                if state != "start":
                    raise IngestError("csv_quote", "aspas em campo não delimitado", row=physical)
                state = "quoted"
            else:
                state = "unquoted"
        if state != "quoted":
            state = "start"
            columns = 1
        yield line
    if state == "quoted":
        raise IngestError("csv_quote", "campo entre aspas não terminado", row=physical)


class CsvTable:
    def __init__(self, data: bytes, dialect: CsvDialect, limits: Limits):
        self.dialect = dialect
        self.limits = limits
        if data.startswith(b"\xef\xbb\xbf") and dialect.encoding != "utf-8-sig":
            raise IngestError("csv_bom", "confirme UTF-8-SIG para arquivo com BOM")
        try:
            self.text = data.decode(dialect.encoding, errors="strict")
        except UnicodeError as exc:
            raise IngestError("csv_encoding", "codificação incompatível") from exc
        last = width = 0
        for row in self.rows(None):
            last = row.number
            width = max(width, row.width)
        if not last:
            raise IngestError("empty_file", "CSV sem registros")
        self.sheets = (SheetInfo(None, last, width),)

    def rows(self, sheet: str | None) -> Iterator[InputRow]:
        if sheet is not None:
            raise IngestError("sheet", "CSV não contém abas")
        reader = csv.reader(
            _checked_lines(self.text, self.dialect.delimiter, self.limits),
            delimiter=self.dialect.delimiter,
            strict=True,
        )
        previous = count = chars = 0
        try:
            for number, fields in enumerate(reader, 1):
                count += len(fields)
                chars += sum(map(len, fields))
                if chars > self.limits.max_decoded_chars_per_file:
                    raise IngestError(
                        "decoded_limit",
                        "conteúdo de células decodificado excede limite",
                        row=number,
                    )
                if number > self.limits.max_scan_rows or count > self.limits.max_scan_cells:
                    raise IngestError("scan_limit", "excesso de registros/células CSV", row=number)
                if any(len(field) > MAX_CELL_TEXT for field in fields):
                    raise IngestError("cell_limit", "campo CSV excede limite", row=number)
                cells = {
                    col: Decoded(RawKind.TEXT if value else RawKind.BLANK, value)
                    for col, value in enumerate(fields, 1)
                }
                yield InputRow(number, cells, previous + 1, reader.line_num, len(fields))
                previous = reader.line_num
        except csv.Error as exc:
            raise IngestError("csv_syntax", "CSV malformado", row=reader.line_num) from exc
