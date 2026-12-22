"""Limites de ingestão local; upload remoto não está habilitado."""

import os
from dataclasses import dataclass


def _positive_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    if not raw.isascii() or not raw.isdecimal() or not 1 <= len(raw) <= 12:
        raise ValueError(f"{name} deve ser um inteiro positivo")
    value = int(raw)
    if value < 1:
        raise ValueError(f"{name} deve ser um inteiro positivo")
    return value


@dataclass(frozen=True, slots=True)
class Limits:
    max_file_bytes: int = 10 * 1024 * 1024
    max_rows_per_source: int = 50_000
    max_columns: int = 100
    max_cells_per_run: int = 1_000_000
    max_zip_uncompressed_bytes: int = 100 * 1024 * 1024
    max_zip_entries: int = 2_000
    max_scan_rows: int = 100_000
    max_scan_columns: int = 256
    max_scan_cells: int = 1_000_000
    max_xml_elements: int = 3_000_000
    max_xml_part_bytes: int = 32 * 1024 * 1024
    max_decoded_chars_per_file: int = 16_000_000
    max_mapped_values_per_run: int = 1_000_000
    max_mapped_chars_per_run: int = 32_000_000

    def __post_init__(self) -> None:
        for name in self.__dataclass_fields__:
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} deve ser inteiro positivo")

    @classmethod
    def from_env(cls) -> "Limits":
        defaults = cls()
        return cls(
            **{
                name: _positive_env("CONFERE_" + name.upper(), getattr(defaults, name))
                for name in cls.__dataclass_fields__
            }
        )

    def validate_region(
        self, *, rows_left: int, cols_left: int, rows_right: int, cols_right: int
    ) -> None:
        for rows, cols in [(rows_left, cols_left), (rows_right, cols_right)]:
            if type(rows) is not int or type(cols) is not int:
                raise ValueError("dimensões devem ser inteiras")
            if not 0 <= rows <= self.max_rows_per_source or not 1 <= cols <= self.max_columns:
                raise ValueError("região fora dos limites configurados")
        if rows_left * cols_left + rows_right * cols_right > self.max_cells_per_run:
            raise ValueError("total de células ultrapassa o limite por execução")
