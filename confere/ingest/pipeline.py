"""Fronteira local de inspeção e preparação, sem motor de comparação."""

import zipfile
import zlib
from collections import Counter
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path

from confere.config import Limits
from confere.domain.contracts import (
    CellRef,
    CellState,
    CellValue,
    CsvDialect,
    FileFormat,
    Layout,
    Profile,
    RawCell,
    RawKind,
    RecordRef,
)
from confere.ingest.csv_reader import CsvTable
from confere.ingest.model import BLANK, Decoded, IngestError, InputRow, SheetInfo, Table
from confere.ingest.normalize import normalize_field, normalize_key
from confere.ingest.source import Snapshot, snapshot, verify_original
from confere.ingest.xlsx_reader import XlsxBook


@contextmanager
def _source_context(side: str):
    """Transporta apenas a posição do erro, sem dados ou caminhos do operador."""
    try:
        yield
    except IngestError as exc:
        if exc.side is None:
            exc.side = side
        raise


@contextmanager
def _open_table(item: Snapshot, dialect: CsvDialect | None, limits: Limits) -> Iterator[Table]:
    if item.source.format is FileFormat.CSV:
        if dialect is None:
            raise IngestError("csv_dialect", "confirme codificação e delimitador CSV")
        yield CsvTable(item.data, dialect, limits)
    else:
        if dialect is not None:
            raise IngestError("xlsx_dialect", "XLSX não aceita dialeto CSV")
        book = None
        try:
            book = XlsxBook(item.data, limits)
            yield book
        except (zipfile.BadZipFile, EOFError, zlib.error, NotImplementedError, OSError) as exc:
            raise IngestError("xlsx_package", "ZIP ilegível, truncado ou não suportado") from exc
        finally:
            if book is not None:
                book.close()


def _sheet(table: Table, name: str | None) -> SheetInfo:
    info = next((sheet for sheet in table.sheets if sheet.name == name), None)
    if info is None:
        raise IngestError("sheet", "aba inexistente")
    if info.hidden:
        raise IngestError("sheet_hidden", "aba oculta não pode ser selecionada")
    return info


def _preview_cell(column: int, raw: Decoded, show_values: bool) -> dict:
    result = {"column": column, "kind": raw.kind.value}
    if show_values:
        result["text"] = raw.text[:120] if raw.text is not None else None
        result["truncated"] = len(raw.text or "") > 120
    return result


def _check_preview(preview: int) -> None:
    if type(preview) is not int or not 0 <= preview <= 20:
        raise IngestError("preview_limit", "prévia deve ter entre 0 e 20 linhas")


def inspect_path(
    path: Path,
    *,
    dialect: CsvDialect | None = None,
    sheet: str | None = None,
    preview: int = 5,
    show_values: bool = False,
    limits: Limits | None = None,
) -> dict:
    limits = limits or Limits.from_env()
    _check_preview(preview)
    item = snapshot(path, "source", limits)
    with _open_table(item, dialect, limits) as table:
        result = {
            "source": item.source.model_dump(mode="json"),
            "sheets": [
                {
                    "name": info.name,
                    "last_row": info.last_row,
                    "last_column": info.last_column,
                    "merged_ranges": len(info.merged_ranges),
                    "hidden": info.hidden,
                    "hidden_rows": len(info.hidden_rows),
                    "hidden_column_ranges": len(info.hidden_columns),
                    "active_filter": info.active_filter,
                    "default_hidden": info.default_hidden,
                }
                for info in table.sheets
            ],
            "preview": [],
        }
        if item.source.format is FileFormat.CSV or sheet is not None:
            info = _sheet(table, sheet)
            if preview:
                rows = table.rows(sheet)
                try:
                    for row in rows:
                        if row.number > preview:
                            break
                        result["preview"].append(
                            {
                                "row": row.number,
                                "hidden": row.hidden,
                                "line_start": row.line_start,
                                "line_end": row.line_end,
                                "cells": [
                                    _preview_cell(col, row.cells.get(col, BLANK), show_values)
                                    for col in range(1, min(info.last_column, 12) + 1)
                                ],
                            }
                        )
                finally:
                    rows.close()
    verify_original(item, limits)
    return result


@dataclass(frozen=True, slots=True)
class PreparedRow:
    record: RecordRef
    raw: tuple[RawCell, ...]
    keys: tuple[CellValue, ...]
    fields: tuple[tuple[str, CellValue], ...]

    @property
    def key(self) -> tuple[str, ...] | None:
        if any(value.state is not CellState.PRESENT for value in self.keys):
            return None
        return tuple(value.normalized for value in self.keys if value.normalized is not None)


@dataclass(slots=True)
class _MappingBudget:
    limit: int
    chars: int = 0

    def charge(self, size: int) -> None:
        self.chars += size
        if self.chars > self.limit:
            raise IngestError("mapping_limit", "orçamento de caracteres mapeados excedido")


class PreparedRegion:
    def __init__(
        self,
        item: Snapshot,
        table: Table,
        profile: Profile,
        right: bool,
        limits: Limits,
        mapping_budget: _MappingBudget,
    ):
        self.item = item
        self.table = table
        self.profile = profile
        self.right = right
        self.mapping_budget = mapping_budget
        self.started = False
        self.layout: Layout = profile.right if right else profile.left
        self.info = _sheet(table, self.layout.sheet)
        if item.source.format != self.layout.format:
            raise IngestError("format_mismatch", "fonte incompatível com o perfil")
        layout = self.layout
        self.last = self.info.last_row if layout.last_data_row is None else layout.last_data_row
        self.width = layout.last_column - layout.first_column + 1
        if (
            layout.header_row > self.info.last_row
            or self.last > self.info.last_row
            or layout.first_data_row > self.info.last_row + 1
            or layout.last_column > self.info.last_column
        ):
            raise IngestError("region", "região fora da extensão observada")
        self.count = max(0, self.last - layout.first_data_row + 1)
        if self.count > limits.max_rows_per_source or self.width > limits.max_columns:
            raise IngestError("region_limit", "região excede limites")
        if self.info.active_filter or self.info.default_hidden:
            raise IngestError(
                "visibility_region", "aba com filtro ativo ou linhas ocultas por padrão"
            )
        if any(
            n == layout.header_row or layout.first_data_row <= n <= self.last
            for n in self.info.hidden_rows
        ) or any(
            start <= layout.last_column and end >= layout.first_column
            for start, end in self.info.hidden_columns
        ):
            raise IngestError("visibility_region", "linha ou coluna oculta na região selecionada")
        # Uma mesclagem que toca cabeçalho ou região de dados não é uma célula independente.
        for r1, c1, r2, c2 in self.info.merged_ranges:
            columns_overlap = c1 <= layout.last_column and c2 >= layout.first_column
            rows_overlap = r1 <= layout.header_row <= r2 or (
                self.count > 0 and r1 <= self.last and r2 >= layout.first_data_row
            )
            if columns_overlap and rows_overlap:
                raise IngestError("merged_region", "célula mesclada na região selecionada")
        self.header_width = self._validate_header()
        self.completed = False

    def _validate_header(self) -> int:
        rows = self.table.rows(self.layout.sheet)
        found = None
        try:
            for row in rows:
                if row.number >= self.layout.header_row:
                    found = row if row.number == self.layout.header_row else None
                    break
        finally:
            rows.close()
        if found is None:
            raise IngestError("header_missing", "cabeçalho inexistente")
        for index in range(self.layout.first_column, self.layout.last_column + 1):
            raw = found.cells.get(index, BLANK)
            if raw.kind is not RawKind.TEXT or not (raw.text or "").strip():
                raise IngestError(
                    "header_invalid",
                    "cabeçalho vazio ou não textual",
                    row=found.number,
                    column=index,
                )
        for mapping in (*self.profile.keys, *self.profile.comparisons):
            column = mapping.right if self.right else mapping.left
            if found.cells[column.index].text != column.header:
                raise IngestError(
                    "header_changed",
                    "cabeçalho difere do perfil",
                    row=found.number,
                    column=column.index,
                )
        return found.width

    def _row(self, row: InputRow) -> PreparedRow:
        layout = self.layout
        record = RecordRef(
            source_id=self.item.source.source_id,
            format=self.item.source.format,
            row=row.number,
            sheet=layout.sheet,
            line_start=row.line_start,
            line_end=row.line_end,
        )
        cells = {}
        for col in range(layout.first_column, layout.last_column + 1):
            raw = row.cells.get(col, BLANK)
            cells[col] = RawCell(
                ref=CellRef(record=record, column=col),
                kind=raw.kind,
                text=raw.text,
                number_format=raw.number_format,
                stored_value=raw.stored_value,
            )
        self.mapping_budget.charge(
            sum(
                sum(
                    len(value or "") for value in (cell.text, cell.number_format, cell.stored_value)
                )
                for cell in (
                    cells[(mapping.right if self.right else mapping.left).index]
                    for mapping in (*self.profile.keys, *self.profile.comparisons)
                )
            )
        )
        keys = tuple(
            normalize_key(cells[(mapping.right if self.right else mapping.left).index], mapping)
            for mapping in self.profile.keys
        )
        fields = tuple(
            (
                rule.rule_id,
                normalize_field(
                    cells[(rule.right if self.right else rule.left).index],
                    rule,
                    right=self.right,
                ),
            )
            for rule in self.profile.comparisons
        )
        return PreparedRow(record, tuple(cells.values()), keys, fields)

    def rows(self) -> Iterator[PreparedRow]:
        with _source_context(self.item.source.source_id):
            yield from self._rows()

    def _rows(self) -> Iterator[PreparedRow]:
        if self.started:
            raise IngestError("region_consumed", "região de preparação é de passagem única")
        self.started = True
        self.completed = False
        next_number = self.layout.first_data_row
        rows = self.table.rows(self.layout.sheet)
        try:
            for row in rows:
                if row.number < next_number:
                    continue
                if row.number > self.last:
                    break
                if self.layout.format is FileFormat.CSV:
                    # Uma linha física completamente vazia é contabilizada explicitamente.
                    if row.width not in (0, self.header_width):
                        raise IngestError(
                            "csv_width", "largura difere do cabeçalho", row=row.number
                        )
                    if row.number != next_number:
                        raise IngestError("csv_gap", "registro lógico ausente", row=next_number)
                else:
                    while next_number < row.number:
                        yield self._row(InputRow(next_number, {}))
                        next_number += 1
                yield self._row(row)
                next_number += 1
            if self.layout.format is FileFormat.XLSX:
                while next_number <= self.last:
                    yield self._row(InputRow(next_number, {}))
                    next_number += 1
            if next_number <= self.last:
                raise IngestError(
                    "region_gap", "região não foi integralmente lida", row=next_number
                )
            self.completed = True
        finally:
            rows.close()


@contextmanager
def open_pair(
    profile: Profile,
    left_path: Path,
    right_path: Path,
    *,
    limits: Limits | None = None,
) -> Iterator[tuple[PreparedRegion, PreparedRegion]]:
    """O consumidor deve terminar as duas iterações antes de publicar resultados."""
    limits = limits or Limits.from_env()
    profile = Profile.model_validate(profile)

    def load(path, side):
        with _source_context(side):
            item = snapshot(path, side, limits)
            if item.source.format != getattr(profile, side).format:
                raise IngestError("format_mismatch", "fonte incompatível com o perfil")
            return item

    a = load(left_path, "left")
    b = load(right_path, "right")
    with ExitStack() as tables:
        budget = _MappingBudget(limits.max_mapped_chars_per_run)
        with _source_context("left"):
            table_a = tables.enter_context(_open_table(a, profile.left.csv, limits))
            left = PreparedRegion(a, table_a, profile, False, limits, budget)
        with _source_context("right"):
            table_b = tables.enter_context(_open_table(b, profile.right.csv, limits))
            right = PreparedRegion(b, table_b, profile, True, limits, budget)
        try:
            limits.validate_region(
                rows_left=left.count,
                cols_left=left.width,
                rows_right=right.count,
                cols_right=right.width,
            )
        except ValueError as exc:
            raise IngestError("region_limit", "orçamento conjunto de células excedido") from exc
        if (left.count + right.count) * (
            len(profile.keys) + len(profile.comparisons)
        ) > limits.max_mapped_values_per_run:
            raise IngestError("mapping_limit", "orçamento de valores mapeados excedido")
        yield left, right
        if not left.completed or not right.completed:
            raise IngestError(
                "incomplete_read", "as duas regiões precisam ser consumidas integralmente"
            )
    for item in (a, b):
        with _source_context(item.source.source_id):
            verify_original(item, limits)


def _summarize(region: PreparedRegion, preview: int, show_values: bool) -> dict:
    states: Counter[str] = Counter()
    count = valid_keys = ready = 0
    samples = []
    for row in region.rows():
        count += 1
        valid_keys += row.key is not None
        values = row.keys + tuple(value for _, value in row.fields)
        states.update(value.state.value for value in values)
        ready += all(value.state is CellState.PRESENT for value in values)
        if len(samples) < preview:
            cells = []
            for value in values:
                cell = {
                    "column": value.source.ref.column,
                    "state": value.state.value,
                    "reason": value.reason,
                }
                if show_values:
                    cell["normalized"] = (
                        value.normalized[:120] if value.normalized is not None else None
                    )
                    cell["truncated"] = len(value.normalized or "") > 120
                cells.append(cell)
            samples.append({"record": row.record.model_dump(mode="json"), "values": cells})
    if count != region.count:
        raise IngestError("region_count", "contagem independente difere das linhas processadas")
    return {
        "source": region.item.source.model_dump(mode="json"),
        "input_rows": count,
        "rows_with_valid_key": valid_keys,
        "rows_ready": ready,
        "rows_pending": count - ready,
        "mapped_states": {state.value: states[state.value] for state in CellState},
        "preview": samples,
    }


def prepare_pair(
    profile: Profile,
    left_path: Path,
    right_path: Path,
    *,
    limits: Limits | None = None,
    preview: int = 5,
    show_values: bool = False,
) -> dict:
    _check_preview(preview)
    with open_pair(profile, left_path, right_path, limits=limits) as (left, right):
        result = {
            "profile_id": profile.profile_id,
            "profile_version": profile.version,
            "left": _summarize(left, preview, show_values),
            "right": _summarize(right, preview, show_values),
        }
    return result
