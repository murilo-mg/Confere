"""Normalizações explícitas, sem inferência de localidade ou conversão de ID."""

import re
import unicodedata
from datetime import date
from decimal import Decimal

from pydantic import TypeAdapter

from confere.domain.contracts import (
    CellState,
    CellValue,
    ComparisonKind,
    ComparisonRule,
    ExactDecimal,
    KeyMapping,
    RawCell,
    RawKind,
)

DECIMAL = TypeAdapter(ExactDecimal)


def _pending(raw: RawCell, *, key: bool = False, trim: bool = False) -> CellValue | None:
    if raw.kind is RawKind.FORMULA:
        return CellValue(source=raw, state=CellState.FORMULA, reason="formula_nao_verificada")
    if raw.kind is RawKind.ERROR:
        return CellValue(source=raw, state=CellState.INVALID, reason="erro_de_origem")
    if raw.kind is RawKind.BLANK or (
        raw.kind is RawKind.TEXT and (key or trim) and not (raw.text or "").strip()
    ):
        return CellValue(source=raw, state=CellState.MISSING, reason="valor_ausente")
    return None


def _invalid(raw: RawCell, reason: str) -> CellValue:
    return CellValue(source=raw, state=CellState.INVALID, reason=reason)


def _present(raw: RawCell, normalized: str) -> CellValue:
    return CellValue(source=raw, state=CellState.PRESENT, normalized=normalized)


def _text(raw: RawCell, trim: bool, casefold: bool, *, key: bool = False) -> CellValue:
    pending = _pending(raw, key=key, trim=trim)
    if pending is not None:
        return pending
    if raw.kind is not RawKind.TEXT:
        return _invalid(raw, "chave_deve_ser_texto" if key else "tipo_textual_esperado")
    assert raw.text is not None
    if key and any(
        unicodedata.category(char) in ("Cc", "Cf", "Cs", "Zl", "Zp") for char in raw.text
    ):
        return _invalid(raw, "chave_com_controle_invisivel")
    value = raw.text.strip() if trim else raw.text
    if casefold:
        value = value.casefold()
    # casefold pode expandir caracteres.
    if len(value) > 32_767:
        return _invalid(raw, "texto_normalizado_excessivo")
    return _present(raw, value)


def normalize_key(raw: RawCell, mapping: KeyMapping) -> CellValue:
    # Não converter número Excel em texto: zeros e precisão podem ter sido perdidos.
    return _text(raw, mapping.trim, mapping.casefold, key=True)


def _parse_decimal(text: str, locale: str) -> Decimal:
    if len(text) > 128:
        raise ValueError("decimal demasiado longo")
    decimal, group = (",", ".") if locale == "pt-BR" else (".", ",")
    sep, dot = re.escape(group), re.escape(decimal)
    pattern = rf"[+-]?(?:[0-9]+|[0-9]{{1,3}}(?:{sep}[0-9]{{3}})+)(?:{dot}[0-9]+)?"
    if not re.fullmatch(pattern, text):
        raise ValueError("decimal incompatível com localidade")
    return Decimal(text.replace(group, "").replace(decimal, "."))


def _parse_date(text: str, fmt: str) -> date:
    if fmt == "%Y-%m-%d" and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return date.fromisoformat(text)
    if fmt in ("%d/%m/%Y", "%m/%d/%Y") and re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", text):
        a, b, year = map(int, text.split("/"))
        day, month = (a, b) if fmt == "%d/%m/%Y" else (b, a)
        return date(year, month, day)
    raise ValueError("data incompatível com formato")


# Formatos numéricos que não acrescentam unidade, fator de escala ou texto.
# O valor armazenado, não o valor arredondado na exibição, continua sendo a base.
_PLAIN_NUMERIC = re.compile(r"(?:[+-]?|\()[#0]+(?:,[#0]+)*(?:\.[#0]+)?(?:[Ee][+-]0+)?\)?")


def _plain_number_format(fmt: str | None) -> bool:
    if fmt is None or fmt.casefold() == "general":
        return True
    sections = fmt.split(";")
    if not 1 <= len(sections) <= 4:
        return False
    for i, section in enumerate(sections):
        if i == 3:
            if section != "@":
                return False
            continue
        section = re.sub(
            r"^\[(?:Black|Blue|Cyan|Green|Magenta|Red|White|Yellow)\]", "", section, flags=re.I
        )
        if not _PLAIN_NUMERIC.fullmatch(section):
            return False
        if section.startswith("(") != section.endswith(")"):
            return False
    return True


def normalize_field(raw: RawCell, rule: ComparisonRule, *, right: bool = False) -> CellValue:
    if rule.kind is ComparisonKind.TEXT:
        return _text(raw, rule.trim, rule.casefold)
    pending = _pending(raw, trim=rule.trim)
    if pending is not None:
        return pending
    assert raw.text is not None
    value = raw.text.strip() if rule.trim else raw.text
    if rule.kind is ComparisonKind.DECIMAL:
        locale = (
            (rule.decimal_locale_right or rule.decimal_locale) if right else rule.decimal_locale
        )
        try:
            if raw.kind is RawKind.TEXT:
                assert locale is not None
                number = _parse_decimal(value, locale)
            elif raw.kind is RawKind.NUMBER:
                if "%" in (raw.number_format or ""):
                    return _invalid(raw, "percentual_sem_regra_de_unidade")
                if not _plain_number_format(raw.number_format):
                    return _invalid(raw, "formato_numerico_sem_regra_de_unidade")
                # O leitor OOXML validou a sintaxe, mas revalidar na fronteira.
                if len(value) > 128 or not re.fullmatch(
                    r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?", value
                ):
                    raise ValueError("lexema inválido")
                number = Decimal(value)
            else:
                return _invalid(raw, "tipo_decimal_esperado")
            exact = DECIMAL.validate_python(number)
            return _present(raw, format(exact, "f"))
        except (ValueError, ArithmeticError):
            return _invalid(raw, "decimal_invalido_ou_fora_dos_limites")
    fmt = (rule.date_format_right or rule.date_format) if right else rule.date_format
    try:
        if raw.kind is RawKind.DATE:
            canonical = date.fromisoformat(value)
            if canonical.isoformat() != value:
                raise ValueError("data não canônica")
        elif raw.kind is RawKind.TEXT:
            assert fmt is not None
            canonical = _parse_date(value, fmt)
        else:
            return _invalid(raw, "tipo_data_esperado")
        return _present(raw, canonical.isoformat())
    except ValueError:
        return _invalid(raw, "data_invalida")
