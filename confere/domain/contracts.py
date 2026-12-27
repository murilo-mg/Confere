"""Contratos v1. Nenhuma leitura de arquivos ou cálculo de conciliação ocorre aqui."""

import re
from datetime import date, datetime
from decimal import Context, Decimal, localcontext
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    WithJsonSchema,
    model_validator,
)

Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")]
SHA256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Positive = Annotated[int, Field(ge=1)]
NonNegative = Annotated[int, Field(ge=0)]
ColumnIndex = Annotated[int, Field(ge=1, le=16384)]
Name = Annotated[str, Field(min_length=1, max_length=255)]


MAX_EXCEL_ROW = 1_048_576
MAX_CELL_TEXT = 32_767
CanonicalText = Annotated[str, Field(min_length=1, max_length=MAX_CELL_TEXT)]


def _decimal_pattern(whole_digits: int) -> str:
    return rf"^-?(?:0|[1-9][0-9]{{0,{whole_digits - 1}}})(?:\.[0-9]{{1,8}})?$"


def _bounded_decimal(value: object, whole_digits: int) -> Decimal:
    # Bound the lexical form before parsing or formatting.
    if isinstance(value, str):
        if len(value) > whole_digits + 10 or not re.fullmatch(
            _decimal_pattern(whole_digits), value
        ):
            raise ValueError("decimal canônico excede a precisão ou escala permitida")
        value = Decimal(value)
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("use uma string decimal finita ou Decimal, nunca float/int")
    parts = value.as_tuple()
    exponent = parts.exponent
    if not isinstance(exponent, int) or exponent < -8 or exponent > whole_digits - 1:
        raise ValueError("escala decimal fora do limite")
    if max(1, len(parts.digits) + exponent) > whole_digits:
        raise ValueError("parte inteira decimal fora do limite")
    return value


def _decimal_input(value: object) -> Decimal:
    return _bounded_decimal(value, 16)


def _difference_input(value: object) -> Decimal:
    return _bounded_decimal(value, 17)


ExactDecimal = Annotated[
    Decimal,
    BeforeValidator(_decimal_input),
    PlainSerializer(lambda value: format(value, "f"), return_type=str, when_used="json"),
    WithJsonSchema({"type": "string", "pattern": _decimal_pattern(16)}),
]
# Uma subtração de dois operandos de 16 dígitos inteiros pode exigir 17.
DifferenceDecimal = Annotated[
    Decimal,
    BeforeValidator(_difference_input),
    PlainSerializer(lambda value: format(value, "f"), return_type=str, when_used="json"),
    WithJsonSchema({"type": "string", "pattern": _decimal_pattern(17)}),
]


def _canonical_date(value: str) -> date:
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("data deve ser canônica AAAA-MM-DD")
    return parsed


def _valid_sheet(value: str) -> bool:
    return (
        bool(value.strip())
        and len(value) <= 31
        and not any(char in "[]:*?/\\" or ord(char) < 32 for char in value)
    )


def _schema_version(value: object) -> int:
    if type(value) is not int or value != 1:
        raise ValueError("versão do esquema deve ser o inteiro 1")
    return value


SchemaVersion = Annotated[Literal[1], BeforeValidator(_schema_version)]


class Contract(BaseModel):
    """Imutabilidade dos campos e rejeição de opções não reconhecidas."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        validate_default=True,
        revalidate_instances="always",
        hide_input_in_errors=True,
    )


class FileFormat(StrEnum):
    XLSX = "xlsx"
    CSV = "csv"


class ComparisonKind(StrEnum):
    TEXT = "text"
    DECIMAL = "decimal"
    DATE = "date"


class CellState(StrEnum):
    PRESENT = "present"
    MISSING = "missing"
    INVALID = "invalid"
    FORMULA = "formula"


class Status(StrEnum):
    MATCHED = "matched"
    DIVERGENT = "divergent"
    ONLY_LEFT = "only_left"
    ONLY_RIGHT = "only_right"
    DUPLICATE = "duplicate"
    INVALID = "invalid"


class CheckStatus(StrEnum):
    MATCHED = "matched"
    DIVERGENT = "divergent"
    INVALID = "invalid"


class ReviewDecision(StrEnum):
    ACKNOWLEDGED = "acknowledged"
    INVESTIGATE = "investigate"
    RESOLVED_EXTERNALLY = "resolved_externally"


class Source(Contract):
    source_id: Identifier
    filename: Name
    format: FileFormat
    sha256: SHA256
    size_bytes: NonNegative

    @model_validator(mode="after")
    def validate_filename(self) -> Self:
        if any(x in self.filename for x in ("/", "\\", ":")) or any(
            ord(x) < 32 or ord(x) == 127 for x in self.filename
        ):
            raise ValueError("filename deve ser um nome de exibição, não um caminho")
        if not self.filename.lower().endswith(f".{self.format.value}"):
            raise ValueError("extensão e formato incompatíveis")
        return self


class CsvDialect(Contract):
    encoding: Literal["utf-8", "utf-8-sig", "cp1252"] = "utf-8"
    delimiter: Literal[";", ",", "\t"] = ";"


class Layout(Contract):
    """Índices absolutos, base 1. CSV: linha lógica incluindo cabeçalho."""

    format: FileFormat
    sheet: Name | None = None
    csv: CsvDialect | None = None
    header_row: Positive = 1
    first_data_row: Positive = 2
    last_data_row: Positive | None = None
    first_column: ColumnIndex = 1
    last_column: ColumnIndex

    @model_validator(mode="after")
    def validate_layout(self) -> Self:
        if self.format is FileFormat.XLSX:
            if self.sheet is None or self.csv is not None:
                raise ValueError("XLSX requer aba e não aceita configuração CSV")
            if not _valid_sheet(self.sheet):
                raise ValueError("nome de aba XLSX inválido")
            if max(self.header_row, self.first_data_row, self.last_data_row or 0) > MAX_EXCEL_ROW:
                raise ValueError("linha excede limite físico XLSX")
        elif self.sheet is not None or self.csv is None:
            raise ValueError("CSV requer dialeto explícito e não possui aba")
        if self.first_data_row <= self.header_row:
            raise ValueError("dados devem começar após o cabeçalho")
        if self.last_data_row is not None and self.last_data_row < self.first_data_row:
            raise ValueError("intervalo de linhas invertido")
        if self.last_column < self.first_column:
            raise ValueError("intervalo de colunas invertido")
        return self


class Column(Contract):
    index: ColumnIndex
    header: Name

    @model_validator(mode="after")
    def validate_header(self) -> Self:
        if not self.header.strip():
            raise ValueError("cabeçalho vazio")
        return self


class KeyMapping(Contract):
    left: Column
    right: Column
    trim: bool = False
    casefold: bool = False


class ComparisonRule(Contract):
    rule_id: Identifier
    left: Column
    right: Column
    kind: ComparisonKind
    absolute_tolerance: ExactDecimal | None = None
    tolerance_days: NonNegative | None = None
    decimal_locale: Literal["pt-BR", "en-US"] | None = None
    decimal_locale_right: Literal["pt-BR", "en-US"] | None = None
    date_format: Literal["%d/%m/%Y", "%Y-%m-%d", "%m/%d/%Y"] | None = None
    date_format_right: Literal["%d/%m/%Y", "%Y-%m-%d", "%m/%d/%Y"] | None = None
    trim: bool = False
    casefold: bool = False

    @model_validator(mode="after")
    def validate_parameters(self) -> Self:
        if self.kind is ComparisonKind.DECIMAL:
            if self.absolute_tolerance is None or self.absolute_tolerance < 0:
                raise ValueError("comparação decimal requer tolerância não negativa")
            if self.decimal_locale is None:
                raise ValueError("comparação decimal requer localidade explícita")
        elif any(
            x is not None
            for x in (self.absolute_tolerance, self.decimal_locale, self.decimal_locale_right)
        ):
            raise ValueError("parâmetros decimais incompatíveis com o tipo")
        if self.kind is ComparisonKind.DATE:
            if self.tolerance_days is None or self.date_format is None:
                raise ValueError("comparação de datas requer formato e tolerância")
        elif any(
            x is not None for x in (self.tolerance_days, self.date_format, self.date_format_right)
        ):
            raise ValueError("parâmetros de data incompatíveis com o tipo")
        if self.casefold and self.kind is not ComparisonKind.TEXT:
            raise ValueError("casefold só é permitido para comparação de texto")
        return self


class Profile(Contract):
    schema_version: SchemaVersion = 1
    profile_id: Identifier
    version: Positive = 1
    name: Name
    cardinality: Literal["1:1"] = "1:1"
    left: Layout
    right: Layout
    keys: Annotated[tuple[KeyMapping, ...], Field(min_length=1, max_length=8)]
    comparisons: Annotated[tuple[ComparisonRule, ...], Field(min_length=1, max_length=50)]

    @model_validator(mode="after")
    def validate_mappings(self) -> Self:
        if len({rule.rule_id for rule in self.comparisons}) != len(self.comparisons):
            raise ValueError("identificadores de regras devem ser únicos")
        for side in ("left", "right"):
            layout = getattr(self, side)
            keys = [getattr(key, side) for key in self.keys]
            if len({key.index for key in keys}) != len(keys):
                raise ValueError(f"coluna de chave repetida: {side}")
            headers: dict[int, str] = {}
            for col in [*keys, *(getattr(rule, side) for rule in self.comparisons)]:
                if not layout.first_column <= col.index <= layout.last_column:
                    raise ValueError(f"coluna fora da região: {side}/{col.index}")
                if col.index in headers and headers[col.index] != col.header:
                    raise ValueError(f"cabeçalhos incompatíveis: {side}/{col.index}")
                headers[col.index] = col.header
        return self


class RecordRef(Contract):
    source_id: Identifier
    format: FileFormat
    row: Positive
    sheet: Name | None = None
    line_start: Positive | None = None
    line_end: Positive | None = None

    @model_validator(mode="after")
    def validate_coordinates(self) -> Self:
        if self.format is FileFormat.XLSX:
            if self.sheet is None or self.line_start is not None or self.line_end is not None:
                raise ValueError("referência XLSX requer aba e linha, não linhas físicas CSV")
            if not _valid_sheet(self.sheet) or self.row > MAX_EXCEL_ROW:
                raise ValueError("coordenada XLSX fora do limite")
        else:
            if self.sheet is not None or self.line_start is None or self.line_end is None:
                raise ValueError("referência CSV requer intervalo de linhas físicas")
            if self.line_start < self.row or self.line_end < self.line_start:
                raise ValueError("intervalo de linhas físicas invertido")
        return self

    @property
    def identity(self) -> tuple[str, str | None, int]:
        return (self.source_id, self.sheet, self.row)


class CellRef(Contract):
    record: RecordRef
    column: ColumnIndex


class RawKind(StrEnum):
    BLANK = "blank"
    TEXT = "text"
    NUMBER = "number"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    TIME = "time"
    DURATION = "duration"
    FORMULA = "formula"
    ERROR = "error"


class RawCell(Contract):
    """Representação decodificada, não os bytes XML originais."""

    ref: CellRef
    kind: RawKind
    text: Annotated[str, Field(max_length=MAX_CELL_TEXT)] | None
    number_format: Annotated[str, Field(max_length=1024)] | None = None
    stored_value: Annotated[str, Field(max_length=MAX_CELL_TEXT)] | None = None

    @model_validator(mode="after")
    def validate_raw(self) -> Self:
        if self.ref.record.format is FileFormat.CSV:
            if (
                self.kind not in (RawKind.TEXT, RawKind.BLANK)
                or self.number_format is not None
                or self.stored_value is not None
            ):
                raise ValueError("CSV contém texto bruto, não tipos ou formatos Excel")
        if self.kind is RawKind.BLANK:
            if self.text not in (None, ""):
                raise ValueError("célula vazia com conteúdo")
        elif not self.text:
            raise ValueError("célula não vazia exige conteúdo")
        return self


class CellValue(Contract):
    """Separar tipo de origem, normalização e estado da interpretação."""

    source: RawCell
    state: CellState
    normalized: CanonicalText | None = None
    reason: Annotated[str, Field(min_length=1, max_length=500)] | None = None

    @model_validator(mode="after")
    def validate_value(self) -> Self:
        kind = self.source.kind
        if kind is RawKind.FORMULA and self.state is not CellState.FORMULA:
            raise ValueError("fórmula exige estado próprio")
        if kind is RawKind.ERROR and self.state is not CellState.INVALID:
            raise ValueError("erro de origem exige estado inválido")
        if kind is RawKind.BLANK and self.state is not CellState.MISSING:
            raise ValueError("célula vazia exige estado ausente")
        if self.state is CellState.PRESENT:
            if self.normalized is None:
                raise ValueError("valor presente exige normalização")
        elif self.normalized is not None:
            raise ValueError("valor pendente não pode parecer normalizado")
        if self.state is CellState.FORMULA:
            if kind is not RawKind.FORMULA or not self.reason:
                raise ValueError("fórmula exige expressão e aviso; cache não é confiável")
        if self.state is CellState.INVALID and not self.reason:
            raise ValueError("valor inválido exige razão")
        if self.state is CellState.MISSING and kind not in (RawKind.BLANK, RawKind.TEXT):
            raise ValueError("valor tipado não pode desaparecer como ausente")
        return self


class FieldCheck(Contract):
    rule_id: Identifier
    kind: ComparisonKind
    status: CheckStatus
    left: CellRef
    right: CellRef
    # Valores canônicos; conteúdo bruto pertence ao registro de ingestão.
    value_left: CanonicalText | None = None
    value_right: CanonicalText | None = None
    difference: DifferenceDecimal | None = None
    difference_days: int | None = None
    reason: Annotated[str, Field(min_length=1, max_length=500)] | None = None

    @model_validator(mode="after")
    def validate_check(self) -> Self:
        if self.status is CheckStatus.INVALID:
            if self.difference is not None or self.difference_days is not None or not self.reason:
                raise ValueError("campo inválido requer razão e não pode produzir diferença")
            if self.value_left is not None and self.value_right is not None:
                raise ValueError("campo pendente não pode ter ambos os valores confirmados")
            for value in (self.value_left, self.value_right):
                if value is not None:
                    if self.kind is ComparisonKind.DECIMAL:
                        _decimal_input(value)
                    elif self.kind is ComparisonKind.DATE:
                        _canonical_date(value)
            return self
        if self.value_left is None or self.value_right is None:
            raise ValueError("comparação válida requer ambos os valores")
        if self.kind is ComparisonKind.DECIMAL:
            if self.difference is None or self.difference_days is not None:
                raise ValueError("comparação decimal requer diferença decimal")
            with localcontext(Context(prec=40)):
                expected = _decimal_input(self.value_right) - _decimal_input(self.value_left)
            if self.difference != expected:
                raise ValueError("diferença decimal não corresponde a B menos A")
        elif self.kind is ComparisonKind.DATE:
            if self.difference_days is None or self.difference is not None:
                raise ValueError("comparação de data requer diferença em dias")
            expected_days = (
                _canonical_date(self.value_right) - _canonical_date(self.value_left)
            ).days
            if self.difference_days != expected_days:
                raise ValueError("diferença em dias não corresponde a B menos A")
        elif self.difference is not None or self.difference_days is not None:
            raise ValueError("comparação de texto não produz diferença numérica")
        return self


class Result(Contract):
    result_id: Identifier
    status: Status
    key: tuple[CanonicalText, ...] | None
    left: tuple[RecordRef, ...] = ()
    right: tuple[RecordRef, ...] = ()
    evidence: Annotated[tuple[CellRef, ...], Field(min_length=1)]
    checks: tuple[FieldCheck, ...] = ()
    reason: Annotated[str, Field(min_length=1, max_length=500)] | None = None

    @model_validator(mode="after")
    def validate_result(self) -> Self:
        rows = self.left + self.right
        identities = {row.identity for row in rows}
        if not rows or len(identities) != len(rows):
            raise ValueError("resultado exige registros distintos")
        if len(set(self.evidence)) != len(self.evidence):
            raise ValueError("evidência repetida")
        if {cell.record for cell in self.evidence} != set(rows):
            raise ValueError("cada registro exige evidência, sem referência externa")
        a, b = len(self.left), len(self.right)
        if self.key is not None and (not self.key or any(not x.strip() for x in self.key)):
            raise ValueError("chave vazia")
        if self.key is None and self.status is not Status.INVALID:
            raise ValueError("chave ausente exige estado inválido")
        if self.status is Status.ONLY_LEFT and (a, b) != (1, 0):
            raise ValueError("somente A requer exatamente um registro em A")
        if self.status is Status.ONLY_RIGHT and (a, b) != (0, 1):
            raise ValueError("somente B requer exatamente um registro em B")
        if self.status is Status.DUPLICATE and max(a, b) < 2:
            raise ValueError("duplicidade requer repetição em alguma fonte")
        if self.status is Status.INVALID:
            if (a, b) not in {(1, 0), (0, 1), (1, 1)} or not self.reason:
                raise ValueError("resultado inválido requer razão e cardinalidade segura")
            if self.key is None and a + b != 1:
                raise ValueError("registros sem chave não podem ser pareados")
            if self.key is not None and ((a, b) != (1, 1) or not self.checks):
                raise ValueError("chave válida em resultado inválido exige par e verificações")
        if self.status in (Status.MATCHED, Status.DIVERGENT):
            if (a, b) != (1, 1) or not self.checks:
                raise ValueError("comparação exige par inequívoco e verificações")
        if self.checks:
            if (a, b) != (1, 1) or self.key is None:
                raise ValueError("não comparar campos de registros sem par inequívoco")
            if len({check.rule_id for check in self.checks}) != len(self.checks):
                raise ValueError("verificação repetida")
            for check in self.checks:
                if check.left.record != self.left[0] or check.right.record != self.right[0]:
                    raise ValueError("verificação aponta para registro incorreto")
                if check.left not in self.evidence or check.right not in self.evidence:
                    raise ValueError("verificação sem evidência")
            statuses = {check.status for check in self.checks}
            expected = (
                Status.INVALID
                if CheckStatus.INVALID in statuses
                else Status.DIVERGENT
                if CheckStatus.DIVERGENT in statuses
                else Status.MATCHED
            )
            if self.status is not expected:
                raise ValueError("estado agregado contradiz verificações de campo")
        return self


class Manifest(Contract):
    schema_version: SchemaVersion = 1
    run_id: Identifier
    software_version: Name
    profile: Profile
    left: Source
    right: Source
    input_rows_left: NonNegative
    input_rows_right: NonNegative
    results: tuple[Result, ...]

    @model_validator(mode="after")
    def validate_run(self) -> Self:
        if self.left.source_id == self.right.source_id:
            raise ValueError("fontes devem ter identificadores distintos")
        if (
            self.profile.left.format != self.left.format
            or self.profile.right.format != self.right.format
        ):
            raise ValueError("formato de fonte incompatível com perfil")
        if len({result.result_id for result in self.results}) != len(self.results):
            raise ValueError("identificador de resultado repetido")
        for side in ("left", "right"):
            source = getattr(self, side)
            layout = getattr(self.profile, side)
            rows = [row for result in self.results for row in getattr(result, side)]
            if len(rows) != getattr(self, f"input_rows_{side}"):
                raise ValueError(f"contagem de controle inconsistente: {side}")
            if len({row.identity for row in rows}) != len(rows):
                raise ValueError(f"registro contabilizado mais de uma vez: {side}")
            for row in rows:
                if row.source_id != source.source_id or row.format != source.format:
                    raise ValueError(f"referência de fonte incorreta: {side}")
                if (
                    row.sheet != layout.sheet
                    or row.row < layout.first_data_row
                    or (layout.last_data_row is not None and row.row > layout.last_data_row)
                ):
                    raise ValueError(f"referência de linha fora da região: {side}")
            # Uma região selecionada não pode omitir linhas silenciosamente.
            ordered = sorted(rows, key=lambda row: row.row)
            if any(row.row != layout.first_data_row + i for i, row in enumerate(ordered)):
                raise ValueError(f"lacuna nas linhas selecionadas: {side}")
            if (
                layout.last_data_row is not None
                and len(rows) != layout.last_data_row - layout.first_data_row + 1
            ):
                raise ValueError(f"região explícita não foi integralmente contabilizada: {side}")
            if source.format is FileFormat.CSV:
                for previous, current in zip(ordered, ordered[1:], strict=False):
                    if (
                        previous.line_end is None
                        or current.line_start is None
                        or previous.line_end >= current.line_start
                    ):
                        raise ValueError(f"linhas físicas CSV sobrepostas: {side}")
        keys = [result.key for result in self.results if result.key is not None]
        if len(set(keys)) != len(keys):
            raise ValueError("grupo de chave contabilizado mais de uma vez")
        rules = {rule.rule_id: rule for rule in self.profile.comparisons}
        for result in self.results:
            if result.key is not None and len(result.key) != len(self.profile.keys):
                raise ValueError("chave incompatível com perfil")
            evidence_columns: dict[RecordRef, set[int]] = {}
            for cell in result.evidence:
                evidence_columns.setdefault(cell.record, set()).add(cell.column)
                layout = (
                    self.profile.left
                    if cell.record.source_id == self.left.source_id
                    else self.profile.right
                )
                if not layout.first_column <= cell.column <= layout.last_column:
                    raise ValueError("evidência fora da região")
            for side in ("left", "right"):
                rows = getattr(result, side)
                expected_key_columns = {getattr(key, side).index for key in self.profile.keys}
                for row in rows:
                    actual_columns = evidence_columns.get(row, set())
                    if not expected_key_columns <= actual_columns:
                        raise ValueError("evidência deve incluir as colunas de chave")
            if result.status in (Status.MATCHED, Status.DIVERGENT) or result.checks:
                if {check.rule_id for check in result.checks} != rules.keys():
                    raise ValueError("verificações não cobrem todas as regras")
            for check in result.checks:
                rule = rules[check.rule_id]
                if (
                    check.kind != rule.kind
                    or check.left.column != rule.left.index
                    or check.right.column != rule.right.index
                ):
                    raise ValueError("verificação incompatível com regra")
                if check.status is CheckStatus.INVALID:
                    continue
                if rule.kind is ComparisonKind.DECIMAL:
                    assert check.difference is not None and rule.absolute_tolerance is not None
                    matches = check.difference.copy_abs() <= rule.absolute_tolerance
                elif rule.kind is ComparisonKind.DATE:
                    assert check.difference_days is not None and rule.tolerance_days is not None
                    matches = abs(check.difference_days) <= rule.tolerance_days
                else:
                    matches = check.value_left == check.value_right
                expected = CheckStatus.MATCHED if matches else CheckStatus.DIVERGENT
                if check.status is not expected:
                    raise ValueError("estado do campo contradiz a regra de comparação")
        return self


class Review(Contract):
    """Evento separado: não modifica o estado original nem as evidências."""

    review_id: Identifier
    run_id: Identifier
    result_id: Identifier
    decision: ReviewDecision
    created_at: datetime
    note: Annotated[str, Field(min_length=1, max_length=2000)] | None = None

    @model_validator(mode="after")
    def validate_time(self) -> Self:
        if self.created_at.utcoffset() is None:
            raise ValueError("timestamp de revisão deve ter fuso explícito")
        return self
