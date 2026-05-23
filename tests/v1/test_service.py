from __future__ import annotations

from decimal import Decimal

import pytest

from app.v1 import service as service_module
from app.v1 import tools
from app.v1.schemas import Account, ExtractedInput, PaymentResult
from app.v1.service import PaymentCollectionService
from app.v1.utils import extract_basic_facts


async def deterministic_extract(user_input: str) -> ExtractedInput:
    return ExtractedInput.model_validate(extract_basic_facts(user_input))


@pytest.mark.asyncio
async def test_happy_path(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_lookup(account_id: str) -> Account:
        return Account(
            account_id=account_id,
            full_name="Nithin Jain",
            dob="1990-05-14",
            aadhaar_last4="4321",
            pincode="400001",
            balance=Decimal("1250.75"),
        )

    async def fake_payment(_payload):
        return PaymentResult(success=True, transaction_id="txn_test")

    monkeypatch.setattr(tools, "lookup_account", fake_lookup)
    monkeypatch.setattr(tools, "process_payment", fake_payment)
    monkeypatch.setattr(service_module, "extract_user_input", deterministic_extract)

    service = PaymentCollectionService()
    assert "account ID" in await service.next_message("Hi")
    assert "full legal name" in await service.next_message("my account id is ACC1001")
    assert "Identity verified" in await service.next_message("Nithin Jain DOB is 1990-05-14")
    assert "cardholder name" in await service.next_message("clear the full amount")
    assert "Payment successful" in await service.next_message(
        "cardholder Nithin Jain card 4532015112830366 expiry 12/2027 cvv 123"
    )


@pytest.mark.asyncio
async def test_verification_failure_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_lookup(account_id: str) -> Account:
        return Account(
            account_id=account_id,
            full_name="Nithin Jain",
            dob="1990-05-14",
            aadhaar_last4="4321",
            pincode="400001",
            balance=Decimal("1250.75"),
        )

    monkeypatch.setattr(tools, "lookup_account", fake_lookup)
    monkeypatch.setattr(service_module, "extract_user_input", deterministic_extract)

    service = PaymentCollectionService()
    await service.next_message("ACC1001")
    await service.next_message("Wrong Name DOB 1990-05-14")
    await service.next_message("Wrong Name Aadhaar 4321")
    response = await service.next_message("Wrong Name pincode 400001")
    assert "cannot continue" in response
