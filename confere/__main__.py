"""CLI local: validação, inspeção, preparação e comparação; sem upload."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from confere.domain.contracts import CsvDialect, Manifest, Profile
from confere.domain.jsonio import MANIFEST_BYTES, PROFILE_BYTES, read_contract
from confere.engine import compare_pair
from confere.ingest.model import IngestError
from confere.ingest.pipeline import inspect_path, prepare_pair
from confere.manifest_output import write_manifest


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
    compare = commands.add_parser("compare", help="conferir duas fontes locais")
    compare.add_argument("profile", type=Path)
    compare.add_argument("--left", required=True, type=Path)
    compare.add_argument("--right", required=True, type=Path)
    compare.add_argument("--manifest", type=Path, help="salvar JSON sensível (destino novo)")
    compare.add_argument("--show-totals", action="store_true", help="exibir totais sensíveis")
    review = commands.add_parser("review", help="abrir ambiente local de revisão")
    source = review.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="conferência fictícia de pedidos")
    source.add_argument("--manifest", type=Path, help="manifesto local validado")
    review.add_argument("--db", type=Path, help="histórico SQLite privado opcional")
    review.add_argument("--port", type=int, default=8765)
    start = commands.add_parser("iniciar", help="selecionar arquivos ou reabrir histórico local")
    start.add_argument("--demo", choices=["pedidos_notas", "estoque"], help="exemplo sem janela")
    start.add_argument("--workspace", type=Path, default=Path("data/workbench"))
    start.add_argument("--port", type=int, default=8765)
    workbench = commands.add_parser("workbench", help="preparar, conferir e revisar localmente")
    mode = workbench.add_mutually_exclusive_group(required=True)
    mode.add_argument("--profile", type=Path)
    mode.add_argument("--resume", help="ID de execução local retida")
    workbench.add_argument("--left", type=Path)
    workbench.add_argument("--right", type=Path)
    workbench.add_argument("--workspace", type=Path, default=Path("data/workbench"))
    workbench.add_argument(
        "--keep", action="store_true", help="reter resultado; limpeza após 24h na próxima abertura"
    )
    workbench.add_argument("--port", type=int, default=8765)
    runs = commands.add_parser("runs", help="listar e excluir execuções gerenciadas")
    runs.add_argument("--workspace", type=Path, default=Path("data/workbench"))
    runs.add_argument("--delete", help="excluir execução pelo ID")
    args = parser.parse_args(argv)

    try:
        if args.command == "iniciar":
            from confere.launcher import launch

            return launch(args.workspace, args.port, args.demo)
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
        elif args.command == "compare":
            profile = read_contract(Profile, args.profile, max_bytes=PROFILE_BYTES)
            comparison = compare_pair(profile, args.left, args.right)
            summary = comparison.summary(show_totals=args.show_totals)
            if args.manifest is not None:
                write_manifest(comparison, args.manifest)
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        elif args.command == "workbench":
            from confere.workbench import serve_workbench

            if args.profile and (args.left is None or args.right is None):
                raise ValueError("informe as duas fontes")
            if args.resume and (args.left or args.right or args.keep):
                raise ValueError("retomada não aceita novas fontes")
            inputs = (args.profile, args.left, args.right) if args.profile else None
            serve_workbench(args.workspace, inputs, args.resume, args.keep, args.port)
        elif args.command == "runs":
            from confere.workspace import RUN_ID, Workspace

            if args.delete is not None and not RUN_ID.fullmatch(args.delete):
                raise ValueError("ID de exclusão inválido")
            with Workspace(args.workspace) as workspace:
                expired = workspace.purge_expired()
                if args.delete:
                    workspace.remove(args.delete)
                print(json.dumps({"expired_removed": expired, "runs": workspace.list()}, indent=2))
        elif args.command == "review":
            from confere.review_app import serve_review

            serve_review(args.manifest, args.db, args.port)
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
        print(f"Operação recusada: {exc}.", file=sys.stderr)
        return 1
    except (OSError, ValueError, RecursionError, sqlite3.Error) as exc:
        print(f"Contrato ou entrada inválida ({type(exc).__name__}).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
