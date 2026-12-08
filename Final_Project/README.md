# Bank Account Service — Unified Final Project (Labs 1–10, Variant 4)

Self-contained Python project uniting all 10 laboratory works of **Professional Python** into one production-ready `bank_account_service` package.

## How Labs 1–10 Are Integrated

| Lab | Topic | Implementation in `Final_Project` |
|---|---|---|
| **Lab 01** | Modular `src/` layout + menu CLI | `src/bank_account_service/cli.py`, `main.py` (`bank-service cli`) |
| **Lab 02** | Data structures, filtering & statistics | `services.py` (`list_accounts` filter/sort), `repositories.py` (`statistics`) |
| **Lab 03** | Generator-based streaming pipelines | `importer.py` (`iter_csv_rows`, `iter_json_rows` using `yield`) |
| **Lab 04** | OOP & `typing.Protocol` + service layer | `repositories.py` (`BankRepositoryProtocol`), `services.py` (`BankService`) |
| **Lab 05** | Reliable CSV/JSON import/export & logging | `importer.py` (`ImportReport` + row validation), `/accounts/import`, `/accounts/export` |
| **Lab 06** | Unit & integration testing (`pytest`) | `tests/test_api.py`, `tests/test_services_and_importer.py`, `tests/test_analytics_and_cli.py` |
| **Lab 07** | SQLite + SQLAlchemy 2.x + Alembic | `models.py` (`CheckConstraint("balance >= 0.0")`), `alembic.ini`, `migrations/` |
| **Lab 08** | FastAPI REST API + async external API | `api.py` (atomic double-entry `/transfers`), `external_api.py` (async NBU FX `/rates/{currency}`) |
| **Lab 09** | Concurrency & `cProfile` profiling | `analytics.py` (`ThreadPoolExecutor` + `cProfile`), `/analytics/parallel`, `bank-service benchmark` |
| **Lab 10** | Packaging, Docker, `.env`, GitHub Actions | `pyproject.toml`, `Dockerfile`, `.env.example`, `.github/workflows/ci.yml` |

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp .env.example .env
```

### Run API, CLI, Import, or Benchmark

```bash
# Start REST API (Swagger UI at http://127.0.0.1:8000/docs)
bank-service serve --reload

# Launch interactive Lab 1 menu CLI
bank-service cli

# Stream-import sample accounts CSV
bank-service import data/sample_accounts.csv

# Export accounts to JSON
bank-service export data/exported_accounts.json

# Run Lab 9 parallel analytics benchmark + cProfile
bank-service benchmark --size 10000 --workers 4
```

### Database Migrations (Alembic)

```bash
alembic upgrade head
```

### Tests & Quality Checks

```bash
pytest -v --cov=bank_account_service --cov-report=term-missing
ruff check .
mypy src
python -m build
```

## Author

Artem Kyrychenko — Software Engineering, Variant 4 (Bank Account Service).
