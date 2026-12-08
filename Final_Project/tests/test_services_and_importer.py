"""Unit tests for streaming importer/exporter (Labs 3 & 5) and BankService (Labs 2 & 4)."""

from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from bank_account_service.importer import (
    export_accounts_csv,
    export_accounts_json,
    import_accounts_from_file,
    iter_csv_rows,
    iter_json_rows,
)
from bank_account_service.repositories import BankRepository
from bank_account_service.services import BankService, NotFoundError


def test_streaming_generators_yield_lazily() -> None:
    csv_gen = iter_csv_rows(
        "full_name,email,account_number,balance\nArtem,artem@lnu.ua,UA1111,100\n"
    )
    row_no, row = next(csv_gen)
    assert row_no == 2
    assert row["account_number"] == "UA1111"

    json_gen = iter_json_rows(
        '[{"full_name": "Artem", "email": "artem@lnu.ua",'
        ' "account_number": "UA1111", "balance": 50}]'
    )
    j_no, j_row = next(json_gen)
    assert j_no == 1
    assert j_row["balance"] == 50


def test_import_from_json_file_and_export(db_session: Session, tmp_path: Path) -> None:
    repo = BankRepository(db_session)
    json_file = tmp_path / "accounts.json"
    json_file.write_text(
        '[{"full_name": "Taras", "email": "taras@lnu.ua",'
        ' "account_number": "UA7777", "balance": 900},'
        ' {"full_name": "X", "email": "bad", "account_number": "1", "balance": 10}]',
        encoding="utf-8",
    )
    report = import_accounts_from_file(json_file, repo)
    assert report.total_rows == 2
    assert report.imported_count == 1
    assert report.skipped_count == 1

    rows = [
        (a.client.full_name, a.client.email, a.account_number, a.balance)
        for a in repo.list_accounts()
    ]
    assert "UA7777" in export_accounts_csv(rows)
    assert '"UA7777"' in export_accounts_json(rows)


def test_service_missing_account_raises_not_found(db_session: Session) -> None:
    service = BankService(BankRepository(db_session))
    with pytest.raises(NotFoundError):
        service.get_account(999)
