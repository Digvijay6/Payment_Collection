from __future__ import annotations

import httpx

from app.core.config import get_settings
from app.v1.schemas import Account, PaymentResult, ProcessPaymentRequest


class AccountNotFoundError(Exception):
    pass


class PaymentApiError(Exception):
    pass


async def lookup_account(account_id: str) -> Account:
    url = f"{get_settings().payment_api_base_url.rstrip('/')}/api/lookup-account"
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(url, json={"account_id": account_id})
    if response.status_code == 404:
        raise AccountNotFoundError("No account found with the provided account_id.")
    if response.status_code >= 400:
        raise PaymentApiError(f"Lookup failed with status {response.status_code}")
    return Account.model_validate(response.json())


async def process_payment(payload: ProcessPaymentRequest) -> PaymentResult:
    url = f"{get_settings().payment_api_base_url.rstrip('/')}/api/process-payment"
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(
            url,
            json=payload.model_dump(mode="json"),
        )
    if response.status_code in (200, 422):
        return PaymentResult.model_validate(response.json())
    raise PaymentApiError(f"Payment failed with status {response.status_code}")

