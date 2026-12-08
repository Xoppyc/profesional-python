"""Async NBU exchange rate client (Lab 8)."""

from typing import Protocol

import httpx

from bank_account_service.config import get_settings
from bank_account_service.schemas import ExchangeRateResponse


class ExternalRateError(Exception):
    """Raised when the upstream NBU exchange rate service fails or omits the currency."""


class ExchangeRateClientProtocol(Protocol):
    async def get_rate(self, currency: str) -> ExchangeRateResponse: ...


class NbuExchangeRateClient:
    """Async HTTPX client fetching official UAH exchange rates from NBU."""

    def __init__(self, url: str | None = None, timeout: float | None = None) -> None:
        settings = get_settings()
        self.url = url or settings.nbu_rates_url
        self.timeout = timeout if timeout is not None else settings.external_api_timeout

    async def get_rate(self, currency: str) -> ExchangeRateResponse:
        code = currency.strip().upper()
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(self.url)
                response.raise_for_status()
                items = response.json()
        except httpx.HTTPError as exc:
            raise ExternalRateError(f"NBU API request failed: {exc}") from exc

        for item in items:
            if str(item.get("cc", "")).upper() == code:
                return ExchangeRateResponse(
                    currency=code,
                    rate_to_uah=float(item["rate"]),
                    exchangedate=str(item.get("exchangedate", "")),
                )
        raise ExternalRateError(f"Currency '{code}' not found in NBU response")
