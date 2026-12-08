"""Streaming CSV/JSON account importer & exporter with row-level validation (Labs 3 & 5)."""

import csv
import io
import json
import logging
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from bank_account_service.repositories import BankRepositoryProtocol
from bank_account_service.schemas import ImportErrorDetail, ImportReport

logger = logging.getLogger(__name__)


@dataclass(slots=True, frozen=True)
class ParsedAccountRecord:
    """Validated client + account record yielded by the streaming pipeline."""

    full_name: str
    email: str
    account_number: str
    balance: float


def _validate_row(raw: dict[str, object], row_number: int) -> ParsedAccountRecord:
    full_name = str(raw.get("full_name", "")).strip()
    email = str(raw.get("email", "")).strip().lower()
    account_number = str(raw.get("account_number", "")).strip().upper()

    if len(full_name) < 2:
        raise ValueError("Invalid 'full_name'")
    if "@" not in email or len(email) < 5:
        raise ValueError("Invalid 'email'")
    if len(account_number) < 4:
        raise ValueError("Invalid 'account_number'")

    try:
        balance = float(str(raw.get("balance", "0")).strip())
    except ValueError as exc:
        raise ValueError(f"Row {row_number}: 'balance' must be numeric") from exc

    if balance < 0.0:
        raise ValueError("Account balance cannot be negative")

    return ParsedAccountRecord(
        full_name=full_name,
        email=email,
        account_number=account_number,
        balance=round(balance, 2),
    )


def iter_csv_rows(content: str) -> Iterator[tuple[int, dict[str, object]]]:
    """Lazily yield (row_number, row_dict) from CSV content."""
    reader = csv.DictReader(io.StringIO(content))
    for idx, row in enumerate(reader, start=2):
        yield idx, dict(row)


def iter_json_rows(content: str) -> Iterator[tuple[int, dict[str, object]]]:
    """Lazily yield (row_number, row_dict) from a JSON array."""
    payload = json.loads(content)
    if not isinstance(payload, list):
        raise ValueError("JSON import payload must be a list of account objects")
    for idx, item in enumerate(payload, start=1):
        yield idx, item if isinstance(item, dict) else {}


def import_accounts_stream(
    rows: Iterator[tuple[int, dict[str, object]]],
    repo: BankRepositoryProtocol,
) -> ImportReport:
    """Stream, validate, and persist accounts while recording invalid rows without aborting."""
    total_rows = 0
    imported_count = 0
    errors: list[ImportErrorDetail] = []

    for row_number, raw in rows:
        total_rows += 1
        try:
            rec = _validate_row(raw, row_number)
            if repo.get_account_by_number(rec.account_number) is not None:
                raise ValueError(f"Duplicate account_number '{rec.account_number}'")
            client = repo.get_or_create_client(rec.full_name, rec.email)
            repo.create_account(client.id, rec.account_number, rec.balance)
            imported_count += 1
        except ValueError as exc:
            logger.warning("Skipping invalid row %d: %s", row_number, exc)
            errors.append(ImportErrorDetail(row_number=row_number, reason=str(exc)))

    return ImportReport(
        total_rows=total_rows,
        imported_count=imported_count,
        skipped_count=len(errors),
        errors=errors,
    )


def import_accounts_from_file(path: Path, repo: BankRepositoryProtocol) -> ImportReport:
    content = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        stream = iter_csv_rows(content)
    elif suffix == ".json":
        stream = iter_json_rows(content)
    else:
        raise ValueError(f"Unsupported extension '{suffix}'; expected .csv or .json")
    return import_accounts_stream(stream, repo)


def export_accounts_csv(rows: list[tuple[str, str, str, float]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["full_name", "email", "account_number", "balance"])
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


def export_accounts_json(rows: list[tuple[str, str, str, float]]) -> str:
    records = [
        {"full_name": name, "email": email, "account_number": acc, "balance": bal}
        for name, email, acc, bal in rows
    ]
    return json.dumps(records, indent=2, ensure_ascii=False)
