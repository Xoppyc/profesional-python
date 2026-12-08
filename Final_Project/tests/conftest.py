"""Shared pytest fixtures with isolated SQLite DB and deterministic NBU FX stub."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from bank_account_service.api import app, get_rate_client
from bank_account_service.database import Base, create_db_engine, get_db
from bank_account_service.schemas import ExchangeRateResponse


class StubExchangeRateClient:
    """Deterministic async stub for NBU FX endpoint tests."""

    async def get_rate(self, currency: str) -> ExchangeRateResponse:
        return ExchangeRateResponse(
            currency=currency.upper(),
            rate_to_uah=41.5,
            exchangedate="08.12.2026",
        )


@pytest.fixture()
def db_session(tmp_path: Path) -> Iterator[Session]:
    db_file = tmp_path / "test_bank.db"
    test_engine = create_db_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=test_engine)
    testing_session = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    with testing_session() as session:
        yield session
    test_engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Iterator[TestClient]:
    def override_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_rate_client] = lambda: StubExchangeRateClient()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
