"""Estruturas intermediárias pequenas; a identidade final usa os contratos v1."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol

from confere.domain.contracts import RawKind


class IngestError(ValueError):
    """Falha de ingestão identificável sem copiar conteúdo do documento."""

    def __init__(
        self, code: str, message: str, *, row: int | None = None, column: int | None = None
    ):
        self.code = code
        self.side: str | None = None
        self.column = column
        self.row = row
        super().__init__(f"{code}: {message}" + (f" (linha {row})" if row is not None else ""))


@dataclass(frozen=True, slots=True)
class Decoded:
    kind: RawKind
    text: str | None
    number_format: str | None = None
    stored_value: str | None = None


BLANK = Decoded(RawKind.BLANK, None)


@dataclass(frozen=True, slots=True)
class InputRow:
    number: int
    cells: dict[int, Decoded]
    line_start: int | None = None
    line_end: int | None = None
    width: int = 0
    hidden: bool = False


@dataclass(frozen=True, slots=True)
class SheetInfo:
    name: str | None
    last_row: int
    last_column: int
    merged_ranges: tuple[tuple[int, int, int, int], ...] = ()
    hidden: bool = False
    hidden_rows: tuple[int, ...] = ()
    hidden_columns: tuple[tuple[int, int], ...] = ()
    active_filter: bool = False
    default_hidden: bool = False


class Table(Protocol):
    @property
    def sheets(self) -> tuple[SheetInfo, ...]: ...
    def rows(self, sheet: str | None) -> Iterator[InputRow]: ...
