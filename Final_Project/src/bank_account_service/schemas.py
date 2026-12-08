"""Pydantic v2 DTOs for banking operations, import/export, FX rates, and analytics."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ClientCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=120)


class ClientResponse(ClientCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int


class AccountCreate(BaseModel):
    account_number: str = Field(..., min_length=4, max_length=32)
    client_id: int = Field(..., gt=0)
    initial_balance: float = Field(0.0, ge=0.0)


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    account_number: str
    client_id: int
    balance: float


class AmountRequest(BaseModel):
    amount: float = Field(..., gt=0.0)


class TransferRequest(BaseModel):
    source_account_id: int = Field(..., gt=0)
    target_account_id: int = Field(..., gt=0)
    amount: float = Field(..., gt=0.0)


class TransferResponse(BaseModel):
    status: str
    source_balance: float
    target_balance: float


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    account_id: int
    operation: str
    amount: float
    created_at: datetime


class AccountStatistics(BaseModel):
    total_accounts: int
    total_balance: float
    average_balance: float | None
    richest_account: AccountResponse | None
    operations_breakdown: dict[str, int] = Field(default_factory=dict)


class ImportErrorDetail(BaseModel):
    row_number: int
    reason: str


class ImportReport(BaseModel):
    total_rows: int
    imported_count: int
    skipped_count: int
    errors: list[ImportErrorDetail]


class ExchangeRateResponse(BaseModel):
    currency: str
    rate_to_uah: float
    exchangedate: str


class ParallelAnalyticsResult(BaseModel):
    total_accounts: int
    total_balance: float
    average_balance: float
    max_balance_account: str | None
    workers_used: int
    elapsed_ms: float
