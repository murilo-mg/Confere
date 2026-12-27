"""Exporta o manifesto e decisões, sem fórmulas ou links executáveis."""

from collections.abc import Iterable, Iterator
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from confere.domain.contracts import Manifest, Review

MAX_XLSX_BYTES = 24 * 1024 * 1024


class ExportError(ValueError):
    pass


def _text(value: str) -> str:
    # openpyxl trunca automaticamente strings maiores; falhar explicitamente.
    try:
        valid_size = len(value.encode("utf-16-le")) // 2 <= 32767
    except UnicodeEncodeError as exc:
        raise ExportError("texto não representável no XLSX; preserve o manifesto") from exc
    if (
        not valid_size
        or ILLEGAL_CHARACTERS_RE.search(value)
        or any(ord(ch) in (0xFFFE, 0xFFFF) for ch in value)
    ):
        raise ExportError("texto excede capacidade XML/XLSX; preserve o manifesto")
    return value


def _reference(row) -> str:
    return (
        f"{row.sheet} • linha {row.row}"
        if row.sheet is not None
        else f"registro {row.row} • linhas físicas {row.line_start}–{row.line_end}"
    )


def _tables(manifest: Manifest, reviews: tuple[Review, ...], manifest_hash: str):
    latest = {event.result_id: event for event in reviews}
    yield (
        "Execução",
        ("Campo", "Valor"),
        (
            ("Execução", manifest.run_id),
            ("SHA-256 manifesto", manifest_hash),
            ("Perfil", manifest.profile.name),
            ("Versão do perfil", manifest.profile.version),
            ("Software", manifest.software_version),
            ("Fonte A", manifest.left.filename),
            ("SHA-256 A", manifest.left.sha256),
            ("Registros A", manifest.input_rows_left),
            ("Fonte B", manifest.right.filename),
            ("SHA-256 B", manifest.right.sha256),
            ("Registros B", manifest.input_rows_right),
            ("Grupos", len(manifest.results)),
            ("Escopo", "Comparação sob regras confirmadas; não é aprovação contábil."),
            ("Decimais", "Texto canônico exato, sem conversão para número binário."),
        ),
    )

    yield (
        "Chaves",
        ("Componente", "Coluna A", "Cabeçalho A", "Coluna B", "Cabeçalho B", "Trim", "Casefold"),
        (
            (
                i,
                key.left.index,
                key.left.header,
                key.right.index,
                key.right.header,
                key.trim,
                key.casefold,
            )
            for i, key in enumerate(manifest.profile.keys, 1)
        ),
    )
    yield (
        "Regras",
        (
            "Regra",
            "Tipo",
            "Coluna A",
            "Cabeçalho A",
            "Coluna B",
            "Cabeçalho B",
            "Tolerância decimal",
            "Tolerância dias",
            "Localidade A",
            "Localidade B",
            "Formato data A",
            "Formato data B",
            "Trim",
            "Casefold",
        ),
        (
            (
                rule.rule_id,
                rule.kind.value,
                rule.left.index,
                rule.left.header,
                rule.right.index,
                rule.right.header,
                format(rule.absolute_tolerance, "f")
                if rule.absolute_tolerance is not None
                else None,
                rule.tolerance_days,
                rule.decimal_locale,
                rule.decimal_locale_right or rule.decimal_locale,
                rule.date_format,
                rule.date_format_right or rule.date_format,
                rule.trim,
                rule.casefold,
            )
            for rule in manifest.profile.comparisons
        ),
    )

    def groups() -> Iterator[tuple]:
        for r in manifest.results:
            event = latest.get(r.result_id)
            keys = r.key or ()
            yield (
                r.result_id,
                r.status.value,
                *keys,
                *([None] * (len(manifest.profile.keys) - len(keys))),
                len(r.left),
                len(r.right),
                r.reason,
                event.decision.value if event else None,
                event.review_id if event else None,
            )

    yield (
        "Grupos",
        (
            "ID",
            "Estado original",
            *(f"Chave {i + 1}" for i in range(len(manifest.profile.keys))),
            "Registros A",
            "Registros B",
            "Motivo",
            "Última decisão",
            "ID da revisão",
        ),
        groups(),
    )

    def checks() -> Iterator[tuple]:
        for r in manifest.results:
            for c in r.checks:
                yield (
                    r.result_id,
                    c.rule_id,
                    c.kind.value,
                    c.status.value,
                    c.value_left,
                    c.value_right,
                    format(c.difference, "f") if c.difference is not None else None,
                    c.difference_days,
                    _reference(c.left.record),
                    c.left.column,
                    _reference(c.right.record),
                    c.right.column,
                    c.reason,
                )

    yield (
        "Verificações",
        (
            "Grupo",
            "Regra",
            "Tipo",
            "Estado",
            "A",
            "B",
            "B − A",
            "Dias B − A",
            "Referência A",
            "Coluna A",
            "Referência B",
            "Coluna B",
            "Motivo",
        ),
        checks(),
    )

    def evidence() -> Iterator[tuple]:
        for r in manifest.results:
            for c in r.evidence:
                rec = c.record
                yield (
                    r.result_id,
                    "A" if rec.source_id == manifest.left.source_id else "B",
                    rec.sheet,
                    rec.row,
                    rec.line_start,
                    rec.line_end,
                    c.column,
                )

    yield (
        "Evidências",
        (
            "Grupo",
            "Fonte",
            "Aba",
            "Registro",
            "Linha física inicial",
            "Linha física final",
            "Coluna",
        ),
        evidence(),
    )
    yield (
        "Revisões",
        ("ID", "Grupo", "Data UTC", "Decisão", "Nota"),
        (
            (e.review_id, e.result_id, e.created_at.isoformat(), e.decision.value, e.note)
            for e in reviews
        ),
    )


def _validate_rows(rows: Iterable[tuple]) -> None:
    for row in rows:
        for value in row:
            if isinstance(value, str):
                _text(value)


def export_xlsx(manifest: Manifest, reviews: tuple[Review, ...], manifest_hash: str) -> bytes:
    if len(manifest_hash) != 64 or any(ch not in "0123456789abcdef" for ch in manifest_hash):
        raise ExportError("hash de manifesto inválido")
    ids = {result.result_id for result in manifest.results}
    if len({event.review_id for event in reviews}) != len(reviews) or any(
        event.run_id != manifest.run_id or event.result_id not in ids for event in reviews
    ):
        raise ExportError("revisão incompatível com execução")
    # Verificar antes de abrir arquivos temporários internos do openpyxl.
    for _, headers, rows in _tables(manifest, reviews, manifest_hash):
        _validate_rows([headers])
        _validate_rows(rows)
    wb = Workbook(write_only=True)
    buffer = BytesIO()
    fill = PatternFill("solid", fgColor="164E43")
    font = Font(color="FFFFFF", bold=True)
    for name, headers, rows in _tables(manifest, reviews, manifest_hash):
        sheet = wb.create_sheet(name)
        sheet.freeze_panes = "A2"
        for i, label in enumerate(headers, 1):
            sheet.column_dimensions[get_column_letter(i)].width = max(15, min(32, len(label) + 3))
        title = []
        for label in headers:
            cell = WriteOnlyCell(sheet, value=label)
            cell.data_type = "s"
            cell.fill, cell.font = fill, font
            title.append(cell)
        sheet.append(title)
        for row in rows:
            cells = []
            for value in row:
                cell = WriteOnlyCell(sheet, value=value)
                if isinstance(value, str):
                    # Fórmulas iniciadas por "=" e strings com URLs ficam texto literal.
                    cell.data_type = "s"
                    cell.alignment = Alignment(vertical="top")
                cells.append(cell)
            sheet.append(cells)
    wb.save(buffer)
    wb.close()
    if buffer.tell() > MAX_XLSX_BYTES:
        raise ExportError("arquivo de exportação excede orçamento local")
    return buffer.getvalue()
