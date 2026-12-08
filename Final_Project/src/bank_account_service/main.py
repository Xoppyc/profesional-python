"""Unified CLI entry point: serve, cli, import, export, benchmark."""

import argparse
from pathlib import Path

import uvicorn

from bank_account_service.analytics import profile_analytics
from bank_account_service.cli import run_interactive_menu
from bank_account_service.database import Base, SessionLocal, engine
from bank_account_service.importer import (
    export_accounts_csv,
    export_accounts_json,
    import_accounts_from_file,
)
from bank_account_service.repositories import BankRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bank-service",
        description="Unified Bank Account Service CLI (Labs 1–10)",
    )
    sub = parser.add_subparsers(dest="command")

    serve_p = sub.add_parser("serve", help="Run FastAPI server via uvicorn")
    serve_p.add_argument("--host", default="0.0.0.0")
    serve_p.add_argument("--port", type=int, default=8000)
    serve_p.add_argument("--reload", action="store_true")

    sub.add_parser("cli", help="Launch interactive Lab 1 menu CLI")

    imp_p = sub.add_parser("import", help="Stream-import accounts from CSV or JSON")
    imp_p.add_argument("file", type=Path)

    exp_p = sub.add_parser("export", help="Export accounts to CSV or JSON")
    exp_p.add_argument("file", type=Path)

    bench_p = sub.add_parser("benchmark", help="Run parallel analytics benchmark with cProfile")
    bench_p.add_argument("--size", type=int, default=10_000)
    bench_p.add_argument("--workers", type=int, default=4)

    return parser


def start(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command in (None, "serve"):
        host = getattr(args, "host", "0.0.0.0")
        port = getattr(args, "port", 8000)
        reload = getattr(args, "reload", False)
        uvicorn.run("bank_account_service.api:app", host=host, port=port, reload=reload)
        return

    if args.command == "cli":
        run_interactive_menu()
        return

    if args.command == "import":
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            report = import_accounts_from_file(args.file, BankRepository(session))
            print(report.model_dump_json(indent=2))
        return

    if args.command == "export":
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            rows = [
                (a.client.full_name, a.client.email, a.account_number, a.balance)
                for a in BankRepository(session).list_accounts()
            ]
        is_json = args.file.suffix.lower() == ".json"
        out = export_accounts_json(rows) if is_json else export_accounts_csv(rows)
        args.file.write_text(out, encoding="utf-8")
        print(f"Exported {len(rows)} accounts to {args.file}")
        return

    if args.command == "benchmark":
        result, profile_text = profile_analytics(sample_size=args.size, workers=args.workers)
        print(result.model_dump_json(indent=2))
        print(profile_text)


if __name__ == "__main__":
    start()
