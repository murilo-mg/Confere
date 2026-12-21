"""Comandos para inspecionar os contratos sem processar documentos."""

import argparse
import json
import sys
from pathlib import Path

from confere.domain.contracts import Manifest, Profile
from confere.domain.jsonio import MANIFEST_BYTES, PROFILE_BYTES, read_contract


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m confere")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="validar um contrato JSON")
    validate.add_argument("kind", choices=["profile", "manifest"])
    validate.add_argument("path", type=Path)
    schema = commands.add_parser("schema", help="exibir JSON Schema")
    schema.add_argument("kind", choices=["profile", "manifest"])
    args = parser.parse_args(argv)
    model = Profile if args.kind == "profile" else Manifest
    if args.command == "schema":
        print(json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2))
        return 0
    try:
        read_contract(
            model, args.path, max_bytes=PROFILE_BYTES if args.kind == "profile" else MANIFEST_BYTES
        )
    except (OSError, ValueError, RecursionError) as exc:
        # Não imprimir os valores rejeitados: um documento pode conter dados sensíveis.
        print(f"Contrato inválido ({type(exc).__name__}).", file=sys.stderr)
        return 1
    print(f"Contrato válido: {args.kind}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
