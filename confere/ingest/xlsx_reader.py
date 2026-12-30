"""Subconjunto OOXML tabular: leitura estrita, sem execução ou extração em disco.

Reutiliza os formatos numéricos do openpyxl, mas lê o valor XML diretamente:
a API de células do openpyxl converte lexemas numéricos em int/float.
"""

import io
import re
import stat
import struct
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from xml.etree.ElementTree import Element, ParseError

from defusedxml import ElementTree as SafeXML
from defusedxml.common import DefusedXmlException
from openpyxl.styles.numbers import BUILTIN_FORMATS, is_date_format, is_timedelta_format

from confere.config import Limits
from confere.domain.contracts import MAX_CELL_TEXT, MAX_EXCEL_ROW, RawKind
from confere.ingest.model import Decoded, IngestError, InputRow, SheetInfo

S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
P = "{http://schemas.openxmlformats.org/package/2006/relationships}"
C = "{http://schemas.openxmlformats.org/package/2006/content-types}"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
REL_ID = "{" + R[:-1] + "}id"
OFFICE_MIME = "application/vnd.openxmlformats-officedocument."
MIME = OFFICE_MIME + "spreadsheetml."
# MS-OI29500 §15.2.12.1: o padrão e o Office usam URIs diferentes.
# Aceitar só os dois identificadores literais para os metadados da raiz.
CORE_REL_TYPES = frozenset(
    {
        "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties",
        "http://schemas.openxmlformats.org/officedocument/2006/relationships/metadata/core-properties",
    }
)
REL_MIME = "application/vnd.openxmlformats-package.relationships+xml"
SHEET_PATH = re.compile(r"xl/worksheets/sheet[1-9][0-9]*\.xml")
THEME_PATH = re.compile(r"xl/theme/theme[1-9][0-9]*\.xml")
REQUIRED = {"[Content_Types].xml", "_rels/.rels", "xl/workbook.xml", "xl/_rels/workbook.xml.rels"}
OPTIONAL = {
    "xl/styles.xml",
    "xl/sharedStrings.xml",
    "docProps/core.xml",
    "docProps/app.xml",
    "docProps/custom.xml",
    "xl/calcChain.xml",
}
COORDINATE = re.compile(r"([A-Z]{1,3})([1-9][0-9]{0,6})")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?")
ESCAPED = re.compile(r"_x([0-9a-fA-F]{4})_")


def _problem(code: str, message: str) -> IngestError:
    return IngestError(code, message)


def _integer(text: str | None, label: str, minimum: int = 0, maximum: int = 10**7) -> int:
    if text is None or not re.fullmatch(r"[0-9]{1,8}", text):
        raise _problem("xlsx_metadata", f"{label} inválido")
    number = int(text)
    if not minimum <= number <= maximum:
        raise _problem("xlsx_metadata", f"{label} fora do limite")
    return number


def _boolean(text: str | None) -> bool:
    if text not in (None, "0", "1", "false", "true"):
        raise _problem("xlsx_metadata", "flag booleana inválida")
    return text in ("1", "true")


@dataclass(frozen=True, slots=True)
class _Visibility:
    columns: tuple[int, int] | None = None
    active_filter: bool = False
    default_hidden: bool = False


def _coordinate(text: str | None) -> tuple[int, int]:
    match = COORDINATE.fullmatch(text or "")
    if not match:
        raise _problem("xlsx_coordinate", "coordenada de célula inválida")
    column = 0
    for char in match[1]:
        column = column * 26 + ord(char) - ord("A") + 1
    row = int(match[2])
    if row > MAX_EXCEL_ROW or column > 16_384:
        raise _problem("xlsx_coordinate", "coordenada fora do Excel")
    return row, column


def _range(text: str | None) -> tuple[int, int, int, int]:
    parts = (text or "").split(":")
    if len(parts) != 2:
        raise _problem("xlsx_coordinate", "intervalo de mesclagem inválido")
    row1, col1 = _coordinate(parts[0])
    row2, col2 = _coordinate(parts[1])
    if row2 < row1 or col2 < col1:
        raise _problem("xlsx_coordinate", "intervalo invertido")
    return row1, col1, row2, col2


def _text(value: str) -> str:
    # ST_Xstring: uma única passagem mantém _x005F_xHHHH_ como texto literal.
    value = ESCAPED.sub(lambda match: chr(int(match[1], 16)), value)
    try:
        value = value.encode("utf-16-le", "surrogatepass").decode("utf-16-le")
    except UnicodeError as exc:
        raise _problem("xlsx_text", "sequência Unicode inválida") from exc
    if len(value) > MAX_CELL_TEXT:
        raise _problem("cell_limit", "texto XLSX excede limite")
    if any(ord(char) < 32 and char not in "\t\n\r" for char in value):
        raise _problem("xlsx_text", "caractere de controle não suportado")
    return value


def _rich_text(node: Element) -> str:
    direct = node.findall(S + "t")
    if direct and (len(direct) != 1 or len(node) != 1):
        raise _problem("xlsx_text", "estrutura de string ambígua")
    pieces = []
    for child in node:
        if child.tag == S + "t":
            if len(child):
                raise _problem("xlsx_text", "texto não escalar")
            pieces.append(child.text or "")
        elif child.tag == S + "r":
            texts = child.findall(S + "t")
            if len(texts) != 1 or any(x.tag not in (S + "rPr", S + "t") for x in child):
                raise _problem("xlsx_text", "rich text não suportado")
            if len(texts[0]):
                raise _problem("xlsx_text", "texto não escalar")
            pieces.append(texts[0].text or "")
        else:
            raise _problem("xlsx_text", "variação de string não suportada")
    return _text("".join(pieces))


def _number(value: str) -> Decimal:
    if len(value) > 128 or not NUMBER.fullmatch(value):
        raise _problem("xlsx_number", "lexema de número inválido")
    number = Decimal(value)
    if not number.is_finite() or abs(number.adjusted()) > 308:
        raise _problem("xlsx_number", "número fora do intervalo suportado")
    return number


def _numeric_cell(value: str, fmt: str, epoch1904: bool) -> Decoded:
    number = _number(value)
    # Seções condicionais/múltiplas de formatos de data podem mudar o tipo
    # exibido segundo o sinal ou o valor. Não inferir neste recorte.
    sections = re.split(r';(?=(?:[^"]*"[^"]*")*[^"]*$)', fmt)
    flags = [is_date_format(section) or is_timedelta_format(section) for section in sections]
    if any(flags) and (len(sections) > 1 or re.search(r"\[\s*[<>=]", fmt)):
        return Decoded(RawKind.ERROR, value, fmt, value)
    if is_timedelta_format(fmt):
        return Decoded(RawKind.DURATION, value, fmt, value)
    if not is_date_format(fmt):
        return Decoded(RawKind.NUMBER, value, fmt, value)
    # Não truncar horário em formato que esconde parte fracionária.
    tokens = re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', "", fmt.split(";")[0]).lower()
    date_token = any(char in tokens for char in "dy")
    time_token = any(char in tokens for char in "hs")
    if not date_token:
        return Decoded(RawKind.TIME, value, fmt, value)
    if number < (0 if epoch1904 else 1) or number >= 3_000_000:
        return Decoded(RawKind.ERROR, value, fmt, value)
    whole = int(number)
    if not epoch1904 and whole == 60:  # 29/02/1900 não existiu.
        return Decoded(RawKind.ERROR, value, fmt, value)
    if time_token or number != whole:
        return Decoded(RawKind.DATETIME, value, fmt, value)
    try:
        epoch = date(1904, 1, 1) if epoch1904 else date(1899, 12, 31)
        day = epoch + timedelta(days=whole - int(not epoch1904 and whole > 60))
    except OverflowError:
        return Decoded(RawKind.ERROR, value, fmt, value)
    return Decoded(RawKind.DATE, day.isoformat(), fmt, value)


class _Counted:
    def __init__(self, stream, expected: int):
        self.stream = stream
        self.expected = expected
        self.count = 0

    def read(self, size: int = -1) -> bytes:
        # iterparse sempre solicita blocos limitados; nunca ler sem teto.
        if size < 0:
            size = self.expected - self.count + 1
        result = self.stream.read(min(size, self.expected - self.count + 1))
        self.count += len(result)
        if self.count > self.expected:
            raise _problem("zip_limit", "tamanho real da parte excede o declarado")
        return result


class _Budget:
    def __init__(self, limit: int):
        self.limit = limit
        self.elements = 0
        self.decoded_chars = 0


def _preflight_directory(data: bytes, limits: Limits) -> None:
    """Limita entradas antes de ZipFile criar objetos ZipInfo.

    Subconjunto ZIP32, sem volumes, concatenação ou central directory extra.
    A validação posterior continua a cargo de zipfile e do leitor OOXML.
    """
    end = data.rfind(b"PK\x05\x06", max(0, len(data) - 65_557))
    if end < 0 or len(data) - end < 22:
        raise _problem("xlsx_package", "diretório central ausente")
    _, disk, cd_disk, local_count, count, size, offset, comment = struct.unpack_from(
        "<4s4H2IH", data, end
    )
    if disk or cd_disk or local_count != count or count == 65_535:
        raise _problem("xlsx_package", "ZIP64 ou múltiplos volumes não suportados")
    if count > limits.max_zip_entries:
        raise _problem("zip_limit", "excesso de partes ZIP")
    if end + 22 + comment != len(data) or offset + size != end:
        raise _problem("xlsx_package", "diretório central inconsistente")
    cursor = offset
    observed = 0
    while cursor < end:
        if end - cursor < 46 or data[cursor : cursor + 4] != b"PK\x01\x02":
            raise _problem("xlsx_package", "entrada de diretório central inválida")
        name, extra, note = struct.unpack_from("<3H", data, cursor + 28)
        cursor += 46 + name + extra + note
        observed += 1
        if observed > limits.max_zip_entries:
            raise _problem("zip_limit", "excesso de partes ZIP")
    if cursor != end or observed != count:
        raise _problem("xlsx_package", "contagem real de partes não confere")


class XlsxBook:
    def __init__(self, data: bytes, limits: Limits):
        self.limits = limits
        _preflight_directory(data, limits)
        self.archive = zipfile.ZipFile(io.BytesIO(data))
        self.parts: dict[str, zipfile.ZipInfo] = {}
        self._budget = _Budget(limits.max_xml_elements)
        try:
            self._initialize()
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        self.archive.close()

    def _initialize(self) -> None:
        infos = self.archive.infolist()
        if len(infos) > self.limits.max_zip_entries:
            raise _problem("zip_limit", "excesso de partes ZIP")
        total = 0
        seen = set()
        for entry in infos:
            name = entry.filename
            if (
                name.casefold() in seen
                or name != entry.orig_filename
                or entry.is_dir()
                or entry.flag_bits & 1
                or stat.S_ISLNK(entry.external_attr >> 16)
                or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            ):
                raise _problem("zip_entry", "parte ZIP duplicada, criptografada ou insegura")
            seen.add(name.casefold())
            if name not in REQUIRED | OPTIONAL and not (
                SHEET_PATH.fullmatch(name) or THEME_PATH.fullmatch(name)
            ):
                raise _problem("xlsx_unsupported_part", "parte OOXML não suportada")
            total += entry.file_size
            if (
                entry.file_size > self.limits.max_xml_part_bytes
                or total > self.limits.max_zip_uncompressed_bytes
            ):
                raise _problem("zip_limit", "limite descomprimido excedido")
            self.parts[name] = entry
        if not REQUIRED <= self.parts.keys():
            raise _problem("xlsx_package", "pacote OOXML incompleto")
        self._content_types()
        roots = self._relationships("_rels/.rels", "")
        if ("officeDocument", "xl/workbook.xml") not in roots.values():
            raise _problem("xlsx_package", "relacionamento principal ausente")
        rels = self._relationships("xl/_rels/workbook.xml.rels", "xl/")
        expected_parts = self.parts.keys() - {
            "[Content_Types].xml",
            "_rels/.rels",
            "xl/_rels/workbook.xml.rels",
        }
        if {target for _, target in (*roots.values(), *rels.values())} != expected_parts:
            raise _problem("xlsx_package", "parte não referenciada")
        if any(kind == "officeDocument" for kind, _ in rels.values()):
            raise _problem("xlsx_relationship", "relacionamento circular")
        workbook = self._tree("xl/workbook.xml", S + "workbook")
        if any(len(workbook.findall(S + name)) > 1 for name in ("workbookPr", "sheets")):
            raise _problem("xlsx_metadata", "metadado de workbook repetido")
        props = workbook.find(S + "workbookPr")
        flag = props.get("date1904", "0") if props is not None else "0"
        if flag not in ("0", "1", "false", "true"):
            raise _problem("xlsx_metadata", "sistema de datas inválido")
        self.epoch1904 = flag in ("1", "true")
        self.formats = self._styles()
        self.strings = self._strings()
        self.sheet_paths: dict[str, str] = {}
        sheets = workbook.find(S + "sheets")
        if sheets is None or not len(sheets):
            raise _problem("xlsx_package", "nenhuma aba")
        metadata = []
        referenced = set()
        names = set()
        for sheet in sheets:
            name = sheet.get("name", "")
            rid = sheet.get(REL_ID)
            state = sheet.get("state", "visible")
            if (
                sheet.tag != S + "sheet"
                or not name.strip()
                or len(name) > 31
                or any(char in "[]:*?/\\" or ord(char) < 32 for char in name)
                or name.casefold() in names
                or state not in ("visible", "hidden", "veryHidden")
                or rid not in rels
                or rels[rid][0] != "worksheet"
            ):
                raise _problem("xlsx_sheet", "metadado de aba inválido ou não suportado")
            path = rels[rid][1]
            if path in referenced:
                raise _problem("xlsx_sheet", "referência a aba repetida")
            names.add(name.casefold())
            referenced.add(path)
            self.sheet_paths[name] = path
            last_row = last_column = 0
            merges = []
            hidden_rows = []
            hidden_columns = []
            active_filter = default_hidden = False
            for event in self._sheet_events(path, self._budget):
                if isinstance(event, InputRow):
                    last_row = event.number
                    last_column = max(last_column, event.width)
                    if event.hidden:
                        hidden_rows.append(event.number)
                elif isinstance(event, _Visibility):
                    if event.columns is not None:
                        hidden_columns.append(event.columns)
                        if len(hidden_columns) > 16_384:
                            raise _problem("scan_limit", "excesso de intervalos de colunas")
                    active_filter |= event.active_filter
                    default_hidden |= event.default_hidden
                else:
                    merges.append(event)
                    if len(merges) > min(self.limits.max_scan_cells, 10_000):
                        raise _problem("scan_limit", "excesso de mesclagens")
            metadata.append(
                SheetInfo(
                    name,
                    last_row,
                    last_column,
                    tuple(merges),
                    state != "visible",
                    tuple(hidden_rows),
                    tuple(hidden_columns),
                    active_filter,
                    default_hidden,
                )
            )
        if referenced != {name for name in self.parts if SHEET_PATH.fullmatch(name)}:
            raise _problem("xlsx_package", "planilha não referenciada")
        # Todas as partes restantes são XML inerte; validar estrutura e limites.
        parsed = REQUIRED | referenced | {"xl/styles.xml", "xl/sharedStrings.xml"}
        for name in self.parts.keys() - parsed:
            for _ in self._blocks(name, None, (), self._budget):
                pass
        self.sheets = tuple(metadata)

    def _blocks(
        self,
        name: str,
        root: str | None,
        paths: tuple[tuple[str, ...], ...],
        budget: _Budget,
        *,
        sheet: bool = False,
        tree: bool = False,
    ) -> Iterator[Element]:
        stack: list[Element] = []
        active: Element | None = None
        block_size = containers = merge_containers = 0
        with self.archive.open(self.parts[name]) as stream:
            reader = _Counted(stream, self.parts[name].file_size)
            try:
                for event, node in SafeXML.iterparse(
                    reader,
                    events=("start", "end"),
                    forbid_dtd=True,
                    forbid_entities=True,
                    forbid_external=True,
                ):
                    if event == "start":
                        stack.append(node)
                        budget.elements += 1
                        if len(stack) > 64 or budget.elements > budget.limit:
                            raise _problem("xml_limit", "limite de profundidade/elementos XML")
                        if len(stack) == 1 and root is not None and node.tag != root:
                            raise _problem("xlsx_xml", "raiz XML incompatível")
                        if len(node.attrib) > 64 or any(
                            len(v) > MAX_CELL_TEXT for v in node.attrib.values()
                        ):
                            raise _problem("xml_limit", "atributo XML excessivo")
                        path = tuple(n.tag for n in stack)
                        if sheet:
                            if path == (S + "worksheet", S + "sheetData"):
                                containers += 1
                            if path == (S + "worksheet", S + "mergeCells"):
                                merge_containers += 1
                                if merge_containers > 1:
                                    raise _problem("xlsx_xml", "coleção de mesclagem repetida")
                            if (
                                path == (S + "worksheet", S + "cols", S + "col")
                                and node.get("style", "0") != "0"
                            ) or (
                                path == (S + "worksheet", S + "sheetData", S + "row")
                                and node.get("s", "0") != "0"
                            ):
                                raise _problem("xlsx_style", "estilo implícito de linha/coluna")
                            if (
                                len(stack) == 3
                                and stack[-2].tag == S + "mergeCells"
                                and node.tag != S + "mergeCell"
                            ):
                                raise _problem("xlsx_xml", "elemento inesperado em mergeCells")
                            if len(stack) == 2 and node.tag not in {
                                S + name
                                for name in (
                                    "sheetPr",
                                    "dimension",
                                    "sheetViews",
                                    "sheetFormatPr",
                                    "cols",
                                    "sheetData",
                                    "sheetProtection",
                                    "autoFilter",
                                    "sortState",
                                    "mergeCells",
                                    "conditionalFormatting",
                                    "dataValidations",
                                    "printOptions",
                                    "pageMargins",
                                    "pageSetup",
                                    "headerFooter",
                                    "rowBreaks",
                                    "colBreaks",
                                    "ignoredErrors",
                                )
                            }:
                                raise _problem(
                                    "xlsx_unsupported_element", "elemento de aba não suportado"
                                )
                            if node.tag == S + "row" and path != (
                                S + "worksheet",
                                S + "sheetData",
                                S + "row",
                            ):
                                raise _problem("xlsx_xml", "linha fora de sheetData")
                            if node.tag == S + "c" and path != (
                                S + "worksheet",
                                S + "sheetData",
                                S + "row",
                                S + "c",
                            ):
                                raise _problem("xlsx_xml", "célula fora da linha")
                            if node.tag == S + "mergeCell" and path != (
                                S + "worksheet",
                                S + "mergeCells",
                                S + "mergeCell",
                            ):
                                raise _problem("xlsx_xml", "mesclagem fora da coleção")
                            if (
                                len(stack) == 3
                                and stack[-2].tag == S + "sheetData"
                                and node.tag != S + "row"
                            ):
                                raise _problem("xlsx_xml", "elemento inesperado em sheetData")
                        if root == S + "sst" and len(stack) == 2 and node.tag != S + "si":
                            raise _problem(
                                "xlsx_text", "elemento de tabela de strings não suportado"
                            )
                        if active is None and (path in paths or (tree and len(stack) == 1)):
                            active = node
                            block_size = 0
                        if active is not None:
                            block_size += 1
                            if block_size > (100_000 if tree else 8192):
                                raise _problem("xml_limit", "bloco XML excessivo")
                    else:
                        if any(len(v or "") > MAX_CELL_TEXT for v in (node.text, node.tail)):
                            raise _problem("cell_limit", "texto XML excessivo")
                        if active is node:
                            yield node
                            active = None
                        if active is None and len(stack) > 1:
                            stack[-2].remove(node)
                            node.clear()
                        stack.pop()
                if sheet and containers != 1:
                    raise _problem("xlsx_xml", "sheetData ausente ou repetido")
                if reader.count != reader.expected:
                    raise _problem("zip_limit", "tamanho real da parte não confere")
            except (ParseError, DefusedXmlException, LookupError, UnicodeError) as exc:
                raise _problem("xlsx_xml", "XML inválido ou proibido") from exc

    def _tree(self, name: str, root: str) -> Element:
        if self.parts[name].file_size > 4 * 1024 * 1024:
            raise _problem("xml_limit", "metadado XML excede 4 MiB")
        nodes = list(self._blocks(name, root, (), self._budget, tree=True))
        if len(nodes) != 1:
            raise _problem("xlsx_xml", "metadado XML inválido")
        return nodes[0]

    def _content_types(self) -> None:
        tree = self._tree("[Content_Types].xml", C + "Types")
        overrides = {}
        defaults = set()
        for node in tree:
            if node.tag == C + "Default":
                ext = node.get("Extension")
                # O Calc declara tipos padrão para imagens/fontes mesmo quando
                # nenhuma dessas partes existe. A allowlist de partes continua
                # proibindo seu conteúdo; aceitamos só a declaração inerte.
                allowed_defaults = {
                    "xml": "application/xml",
                    "rels": REL_MIME,
                    "fntdata": "application/x-fontdata",
                    "jpeg": "image/jpeg",
                    "png": "image/png",
                }
                if ext in defaults or ext not in allowed_defaults:
                    raise _problem("xlsx_type", "tipo de parte não suportado")
                defaults.add(ext)
                expected = allowed_defaults[ext]
                if node.get("ContentType") != expected:
                    raise _problem("xlsx_type", "tipo padrão incompatível")
            elif node.tag == C + "Override":
                name = node.get("PartName", "")
                if not name.startswith("/") or name[1:] not in self.parts or name in overrides:
                    raise _problem("xlsx_type", "tipo de parte inconsistente")
                overrides[name] = node.get("ContentType")
            else:
                raise _problem("xlsx_type", "metadado de tipo não suportado")
        if not {"xml", "rels"} <= defaults:
            raise _problem("xlsx_type", "tipos padrão XML/rels ausentes")
        # O Calc 24.2 também declara explicitamente os dois arquivos .rels.
        # Essas declarações opcionais devem repetir o tipo padrão obrigatório.
        expected = {
            "/_rels/.rels": REL_MIME,
            "/xl/_rels/workbook.xml.rels": REL_MIME,
            "/xl/workbook.xml": MIME + "sheet.main+xml",
            "/xl/styles.xml": MIME + "styles+xml",
            "/xl/sharedStrings.xml": MIME + "sharedStrings+xml",
            "/xl/calcChain.xml": MIME + "calcChain+xml",
            "/docProps/core.xml": "application/vnd.openxmlformats-package.core-properties+xml",
            "/docProps/app.xml": OFFICE_MIME + "extended-properties+xml",
            "/docProps/custom.xml": OFFICE_MIME + "custom-properties+xml",
        }
        for name in self.parts:
            if SHEET_PATH.fullmatch(name):
                expected["/" + name] = MIME + "worksheet+xml"
            elif THEME_PATH.fullmatch(name):
                expected["/" + name] = "application/vnd.openxmlformats-officedocument.theme+xml"
        for name in self.parts.keys() - {
            "[Content_Types].xml",
            "_rels/.rels",
            "xl/_rels/workbook.xml.rels",
        }:
            if overrides.get("/" + name) != expected.get("/" + name):
                raise _problem("xlsx_type", "tipo OOXML incompatível")
        if any(
            name not in expected or value != expected[name] for name, value in overrides.items()
        ):
            raise _problem("xlsx_type", "tipo OOXML não suportado")

    def _relationships(self, name: str, prefix: str) -> dict[str, tuple[str, str]]:
        root = self._tree(name, P + "Relationships")
        result = {}
        targets = set()
        for item in root:
            rid = item.get("Id")
            target = item.get("Target", "")
            typ = item.get("Type", "")
            if (
                item.tag != P + "Relationship"
                or not rid
                or rid in result
                or item.get("TargetMode", "Internal") != "Internal"
            ):
                raise _problem("xlsx_relationship", "relação externa ou inválida")
            path = target[1:] if target.startswith("/") else prefix + target
            if path not in self.parts or path in targets:
                raise _problem("xlsx_relationship", "destino ausente ou repetido")
            allowed = {
                "xl/workbook.xml": R + "officeDocument",
                "xl/styles.xml": R + "styles",
                "xl/sharedStrings.xml": R + "sharedStrings",
                "xl/calcChain.xml": R + "calcChain",
                "docProps/app.xml": R + "extended-properties",
                "docProps/custom.xml": R + "custom-properties",
            }
            if SHEET_PATH.fullmatch(path):
                allowed[path] = R + "worksheet"
            if THEME_PATH.fullmatch(path):
                allowed[path] = R + "theme"
            compatible = (
                typ in CORE_REL_TYPES
                if path == "docProps/core.xml" and name == "_rels/.rels"
                else allowed.get(path) == typ
            )
            if (
                not compatible
                or (prefix == "" and path.startswith("xl/") and path != "xl/workbook.xml")
                or (prefix and not path.startswith("xl/"))
            ):
                raise _problem("xlsx_relationship", "tipo de relacionamento incompatível")
            targets.add(path)
            result[rid] = (typ.rsplit("/", 1)[-1], path)
        return result

    def _styles(self) -> tuple[str, ...]:
        if "xl/styles.xml" not in self.parts:
            return ("General",)
        root = self._tree("xl/styles.xml", S + "styleSheet")
        # Estilo diferencial pode alterar a unidade/tipo mostrado conforme condição;
        # não executar a fórmula de formatação nem inferir o ramo.
        if any(
            node.find(S + "numFmt") is not None for node in root.findall(S + "dxfs/" + S + "dxf")
        ):
            raise _problem("xlsx_style", "formato numérico diferencial não suportado")
        formats = dict(BUILTIN_FORMATS)
        custom = root.find(S + "numFmts")
        if custom is not None:
            for node in custom:
                index = _integer(node.get("numFmtId"), "numFmtId", 164)
                code = node.get("formatCode", "")
                if node.tag != S + "numFmt" or index in formats or not code or len(code) > 1024:
                    raise _problem("xlsx_style", "formato numérico inválido")
                formats[index] = code
        if any(len(root.findall(S + tag)) > 1 for tag in ("numFmts", "cellStyleXfs", "cellXfs")):
            raise _problem("xlsx_style", "coleção de formato repetida")
        base = root.find(S + "cellStyleXfs")
        styles = root.find(S + "cellXfs")
        if styles is None or not len(styles):
            raise _problem("xlsx_style", "estilos de célula ausentes")
        if len(styles) > 10_000 or (base is not None and len(base) > 10_000):
            raise _problem("xml_limit", "excesso de estilos")

        def format_id(node: Element) -> int:
            index = _integer(node.get("numFmtId", "0"), "numFmtId")
            if node.tag != S + "xf" or index not in formats:
                raise _problem("xlsx_style", "formato numérico não suportado")
            return index

        base_ids = [format_id(node) for node in base] if base is not None else []
        result = []
        for node in styles:
            index = format_id(node)
            applied = node.get("applyNumberFormat")
            if applied not in (None, "0", "1", "false", "true"):
                raise _problem("xlsx_style", "flag de formato inválida")
            parent = node.get("xfId")
            if parent is not None:
                parent_index = _integer(parent, "estilo-base", 0, len(base_ids) - 1)
                inherited = base_ids[parent_index]
                if formats[inherited] != formats[index]:
                    if applied in ("0", "false"):
                        # Formatos conflitantes: não interpretar pelo valor errado.
                        raise _problem("xlsx_style", "herança de formato ambígua")
                    if formats[inherited].casefold() != "general" and applied not in ("1", "true"):
                        raise _problem("xlsx_style", "herança de formato ambígua")
            result.append(formats[index])
        return tuple(result)

    def _strings(self) -> tuple[str, ...]:
        if "xl/sharedStrings.xml" not in self.parts:
            return ()
        strings = []
        chars = 0
        for node in self._blocks(
            "xl/sharedStrings.xml",
            S + "sst",
            ((S + "sst", S + "si"),),
            self._budget,
        ):
            value = _rich_text(node)
            strings.append(value)
            chars += len(value)
            if len(strings) > self.limits.max_scan_cells or chars > 8_000_000:
                raise _problem("xml_limit", "tabela de strings excede limite")
        return tuple(strings)

    def _cell(self, cell: Element) -> Decoded:
        if any(attr not in ("r", "s", "t") for attr in cell.attrib):
            raise _problem("xlsx_cell", "metadado de célula não suportado")
        style = _integer(cell.get("s", "0"), "estilo", 0, len(self.formats) - 1)
        fmt = self.formats[style]
        kind = cell.get("t", "n")
        formulas = cell.findall(S + "f")
        values = cell.findall(S + "v")
        strings = cell.findall(S + "is")
        if (
            len(formulas) > 1
            or len(values) > 1
            or len(strings) > 1
            or any(child.tag not in (S + "f", S + "v", S + "is") for child in cell)
        ):
            raise _problem("xlsx_cell", "estrutura de célula não suportada")
        if any(len(node) for node in (*formulas, *values)):
            raise _problem("xlsx_cell", "valor de célula não escalar")
        value = values[0].text if values else None
        if formulas:
            formula = formulas[0]
            if formula.get("t", "normal") != "normal" or formula.get("ref") or not formula.text:
                raise _problem("xlsx_formula", "fórmula compartilhada/matricial não suportada")
            return Decoded(RawKind.FORMULA, _text("=" + formula.text), fmt)
        if kind == "inlineStr":
            if values:
                raise _problem("xlsx_cell", "string inline inválida")
            # openpyxl grava string vazia como inlineStr sem elemento is.
            decoded = _rich_text(strings[0]) if strings else ""
            return Decoded(RawKind.TEXT if decoded else RawKind.BLANK, decoded, fmt)
        if strings or kind not in ("s", "str", "n", "b", "d", "e"):
            raise _problem("xlsx_cell", "tipo de célula não suportado")
        if value is None or value == "":
            if kind not in ("n", "str"):
                raise _problem("xlsx_cell", "valor obrigatório ausente")
            return Decoded(RawKind.BLANK, None, fmt)
        if kind == "s":
            idx = _integer(value, "índice de string", 0, len(self.strings) - 1)
            decoded = self.strings[idx]
            return Decoded(RawKind.TEXT if decoded else RawKind.BLANK, decoded, fmt)
        if kind == "str":
            # str é o tipo de resultado textual de fórmula; sem expressão não
            # há prova suficiente de que é um texto de entrada.
            return Decoded(RawKind.ERROR, _text(value), fmt)
        if kind == "b":
            if value not in ("0", "1"):
                raise _problem("xlsx_cell", "booleano inválido")
            return Decoded(RawKind.BOOLEAN, "true" if value == "1" else "false", fmt, value)
        if kind == "e":
            return Decoded(RawKind.ERROR, _text(value), fmt)
        if kind == "d":
            try:
                if date.fromisoformat(value).isoformat() == value:
                    return Decoded(RawKind.DATE, value, fmt, value)
            except ValueError:
                pass
            try:
                datetime.fromisoformat(value)
                return Decoded(RawKind.DATETIME, value, fmt, value)
            except ValueError:
                return Decoded(RawKind.ERROR, _text(value), fmt, value)
        return _numeric_cell(value, fmt, self.epoch1904)

    def _sheet_events(
        self, path: str, budget: _Budget
    ) -> Iterator[InputRow | tuple[int, int, int, int] | _Visibility]:
        root = S + "worksheet"
        paths = (
            (root, S + "sheetData", S + "row"),
            (root, S + "mergeCells", S + "mergeCell"),
            (root, S + "cols", S + "col"),
            (root, S + "autoFilter"),
            (root, S + "sheetFormatPr"),
        )
        previous = count = 0
        for node in self._blocks(path, root, paths, budget, sheet=True):
            if node.tag == S + "mergeCell":
                yield _range(node.get("ref"))
                continue
            if node.tag == S + "col":
                start = _integer(node.get("min"), "coluna inicial", 1, 16_384)
                end = _integer(node.get("max"), "coluna final", start, 16_384)
                if _boolean(node.get("hidden")):
                    yield _Visibility(columns=(start, end))
                continue
            if node.tag == S + "autoFilter":
                # Um autofiltro sem critérios apenas habilita o botão de filtro.
                if node.findall(S + "filterColumn"):
                    yield _Visibility(active_filter=True)
                continue
            if node.tag == S + "sheetFormatPr":
                if _boolean(node.get("zeroHeight")):
                    yield _Visibility(default_hidden=True)
                continue
            number = _integer(node.get("r"), "linha", 1, MAX_EXCEL_ROW)
            if number <= previous or number > self.limits.max_scan_rows:
                raise _problem("xlsx_coordinate", "linhas repetidas, fora de ordem ou excessivas")
            previous = number
            cells = {}
            column = 0
            for child in node:
                if child.tag != S + "c":
                    raise _problem("xlsx_cell", "elemento de linha não suportado")
                r, c = _coordinate(child.get("r"))
                if r != number or c <= column or c > self.limits.max_scan_columns:
                    raise _problem(
                        "xlsx_coordinate", "células repetidas, fora de ordem ou excessivas"
                    )
                column = c
                count += 1
                if count > self.limits.max_scan_cells:
                    raise _problem("scan_limit", "excesso de células XLSX")
                decoded = self._cell(child)
                budget.decoded_chars += sum(
                    len(value or "")
                    for value in (decoded.text, decoded.stored_value, decoded.number_format)
                )
                if budget.decoded_chars > self.limits.max_decoded_chars_per_file:
                    raise _problem(
                        "decoded_limit", "conteúdo de células decodificado excede limite"
                    )
                cells[c] = decoded
            yield InputRow(number, cells, width=column, hidden=_boolean(node.get("hidden")))

    def rows(self, sheet: str | None) -> Iterator[InputRow]:
        if sheet is None or sheet not in self.sheet_paths:
            raise _problem("sheet", "aba inexistente")
        for event in self._sheet_events(
            self.sheet_paths[sheet], _Budget(self.limits.max_xml_elements)
        ):
            if isinstance(event, InputRow):
                yield event
