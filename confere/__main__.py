"""CLI local: validação, inspeção e preparação; sem upload."""

import argparse
import json
import sys
from pathlib import Path

from confere.domain.contracts import CsvDialect, Manifest, Profile
from confere.domain.jsonio import MANIFEST_BYTES, PROFILE_BYTES, read_contract
from confere.ingest.model import IngestError
from confere.ingest.pipeline import inspect_path, prepare_pair


def _preview_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--preview", type=int, default=5, help="prévia de 0 a 20 linhas")
    parser.add_argument(
        "--show-values", action="store_true", help="exibir dados locais na prévia (sensíveis)"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m confere")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="validar um contrato JSON")
    validate.add_argument("kind", choices=["profile", "manifest"])
    validate.add_argument("path", type=Path)
    schema = commands.add_parser("schema", help="exibir JSON Schema")
    schema.add_argument("kind", choices=["profile", "manifest"])
    inspect = commands.add_parser("inspect", help="inspecionar estrutura local CSV/XLSX")
    inspect.add_argument("path", type=Path)
    inspect.add_argument("--encoding", choices=["utf-8", "utf-8-sig", "cp1252"])
    inspect.add_argument("--delimiter", choices=["semicolon", "comma", "tab"])
    inspect.add_argument("--sheet")
    _preview_options(inspect)
    prepare = commands.add_parser("prepare", help="preparar duas regiões conforme perfil")
    prepare.add_argument("profile", type=Path)
    prepare.add_argument("--left", required=True, type=Path)
    prepare.add_argument("--right", required=True, type=Path)
    _preview_options(prepare)
    args = parser.parse_args(argv)

    try:
        if args.command == "inspect":
            if (args.encoding is None) != (args.delimiter is None):
                raise IngestError("csv_dialect", "especifique codificação e delimitador juntos")
            dialect = None
            if args.encoding is not None:
                delimiter = {"semicolon": ";", "comma": ",", "tab": "\t"}[args.delimiter]
                dialect = CsvDialect(encoding=args.encoding, delimiter=delimiter)
            result = inspect_path(
                args.path,
                dialect=dialect,
                sheet=args.sheet,
                preview=args.preview,
                show_values=args.show_values,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "prepare":
            profile = read_contract(Profile, args.profile, max_bytes=PROFILE_BYTES)
            result = prepare_pair(
                profile, args.left, args.right, preview=args.preview, show_values=args.show_values
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            model = Profile if args.kind == "profile" else Manifest
            if args.command == "schema":
                print(json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2))
            else:
                read_contract(
                    model,
                    args.path,
                    max_bytes=PROFILE_BYTES if args.kind == "profile" else MANIFEST_BYTES,
                )
                print(f"Contrato válido: {args.kind}.")
    except IngestError as exc:
        # Mensagens de IngestError não incluem conteúdo ou caminhos fornecidos.
        print(f"Ingestão recusada: {exc}.", file=sys.stderr)
        return 1
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Contrato ou entrada inválida ({type(exc).__name__}).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
