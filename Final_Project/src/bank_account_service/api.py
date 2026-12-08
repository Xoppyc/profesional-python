"""FastAPI REST API uniting banking CRUD, double-entry transfers, import/export, FX, analytics."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from bank_account_service import __version__
from bank_account_service.analytics import compute_parallel_analytics
from bank_account_service.config import get_settings
from bank_account_service.database import Base, engine, get_db
from bank_account_service.external_api import (
    ExchangeRateClientProtocol,
    ExternalRateError,
    NbuExchangeRateClient,
)
from bank_account_service.importer import (
    export_accounts_csv,
    export_accounts_json,
    import_accounts_stream,
    iter_csv_rows,
    iter_json_rows,
)
from bank_account_service.models import Account, Client, Transaction
from bank_account_service.repositories import BankRepository
from bank_account_service.schemas import (
    AccountCreate,
    AccountResponse,
    AccountStatistics,
    AmountRequest,
    ClientCreate,
    ClientResponse,
    ExchangeRateResponse,
    ImportReport,
    ParallelAnalyticsResult,
    TransactionResponse,
    TransferRequest,
    TransferResponse,
)
from bank_account_service.services import (
    BankService,
    DuplicateResourceError,
    InsufficientFundsError,
    InvalidTransferError,
    NotFoundError,
)

settings = get_settings()
logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


def get_service(db: Annotated[Session, Depends(get_db)]) -> BankService:
    return BankService(BankRepository(db))


def get_rate_client() -> ExchangeRateClientProtocol:
    return NbuExchangeRateClient()


ServiceDep = Annotated[BankService, Depends(get_service)]
DbSession = Annotated[Session, Depends(get_db)]
RateClientDep = Annotated[ExchangeRateClientProtocol, Depends(get_rate_client)]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    logger.info("Bank Account Service v%s started (%s)", __version__, settings.app_env)
    yield


app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description="Unified Bank Account & Double-Entry Transfer REST API (Labs 1–10, Variant 4).",
    lifespan=lifespan,
)


@app.get("/health", tags=["system"])
def health_status() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "bank-account-service",
        "version": __version__,
        "environment": settings.app_env,
    }


@app.post(
    "/clients",
    response_model=ClientResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["clients"],
)
def create_client(payload: ClientCreate, service: ServiceDep) -> Client:
    try:
        return service.create_client(payload.full_name, payload.email)
    except DuplicateResourceError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@app.get("/clients", response_model=list[ClientResponse], tags=["clients"])
def list_clients(service: ServiceDep) -> list[Client]:
    return service.list_clients()


@app.post(
    "/accounts",
    response_model=AccountResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["accounts"],
)
def create_account(payload: AccountCreate, service: ServiceDep) -> Account:
    try:
        return service.create_account(
            payload.client_id, payload.account_number, payload.initial_balance
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DuplicateResourceError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@app.get("/accounts", response_model=list[AccountResponse], tags=["accounts"])
def list_accounts(
    service: ServiceDep,
    min_balance: float | None = Query(default=None, ge=0.0),
    sort_by: str = Query(default="id", pattern="^(id|balance|account_number)$"),
) -> list[Account]:
    return service.list_accounts(min_balance=min_balance, sort_by=sort_by)


@app.get("/accounts/statistics", response_model=AccountStatistics, tags=["analytics"])
def account_statistics(service: ServiceDep) -> dict[str, object]:
    return service.statistics()


@app.get("/accounts/export", tags=["import-export"])
def export_accounts_endpoint(
    db: DbSession,
    fmt: str = Query(default="csv", pattern="^(csv|json)$"),
) -> Response:
    accounts = BankRepository(db).list_accounts()
    rows = [(a.client.full_name, a.client.email, a.account_number, a.balance) for a in accounts]
    if fmt == "json":
        return Response(content=export_accounts_json(rows), media_type="application/json")
    return Response(content=export_accounts_csv(rows), media_type="text/csv")


@app.post("/accounts/import", response_model=ImportReport, tags=["import-export"])
async def import_accounts_endpoint(
    db: DbSession,
    file: UploadFile = File(...),
) -> ImportReport:
    raw_bytes = await file.read()
    content = raw_bytes.decode("utf-8")
    filename = (file.filename or "").lower()
    try:
        stream = iter_json_rows(content) if filename.endswith(".json") else iter_csv_rows(content)
        return import_accounts_stream(stream, BankRepository(db))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@app.get("/accounts/{account_id}", response_model=AccountResponse, tags=["accounts"])
def get_account(account_id: int, service: ServiceDep) -> Account:
    try:
        return service.get_account(account_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@app.get(
    "/accounts/{account_id}/transactions",
    response_model=list[TransactionResponse],
    tags=["accounts"],
)
def get_transactions(account_id: int, service: ServiceDep) -> list[Transaction]:
    try:
        return service.list_transactions(account_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@app.post("/accounts/{account_id}/deposit", response_model=AccountResponse, tags=["operations"])
def deposit(account_id: int, payload: AmountRequest, service: ServiceDep) -> Account:
    try:
        return service.deposit(account_id, payload.amount)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@app.post("/accounts/{account_id}/withdraw", response_model=AccountResponse, tags=["operations"])
def withdraw(account_id: int, payload: AmountRequest, service: ServiceDep) -> Account:
    try:
        return service.withdraw(account_id, payload.amount)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InsufficientFundsError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@app.post("/transfers", response_model=TransferResponse, tags=["operations"])
def transfer(payload: TransferRequest, service: ServiceDep) -> TransferResponse:
    try:
        source, target = service.transfer(
            payload.source_account_id, payload.target_account_id, payload.amount
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (InsufficientFundsError, InvalidTransferError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return TransferResponse(
        status="success",
        source_balance=source.balance,
        target_balance=target.balance,
    )


@app.get("/analytics/parallel", response_model=ParallelAnalyticsResult, tags=["analytics"])
def parallel_analytics(
    service: ServiceDep,
    workers: int = Query(default=4, ge=1, le=16),
) -> ParallelAnalyticsResult:
    pairs = [(a.account_number, a.balance) for a in service.list_accounts()]
    return compute_parallel_analytics(pairs, workers=workers)


@app.get("/rates/{currency}", response_model=ExchangeRateResponse, tags=["external"])
async def exchange_rate(currency: str, client: RateClientDep) -> ExchangeRateResponse:
    try:
        return await client.get_rate(currency)
    except ExternalRateError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
