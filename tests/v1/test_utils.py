from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.v1.schemas import ExtractedInput
from app.v1.utils import (
    is_valid_payment_amount,
    luhn_valid,
    parse_amount,
    parse_date,
    valid_cvv,
    valid_expiry,
)


def test_parse_date_formats() -> None:
    assert parse_date("I was born on 14th May 1990") == "1990-05-14"
    assert parse_date("DOB is May 14, 90") == "1990-05-14"
    assert parse_date("14-05-1990") == "1990-05-14"
    assert parse_date("1988-02-29") == "1988-02-29"


def test_amount_validation() -> None:
    assert parse_amount("I want to pay a thousand rupees") == Decimal("1000.00")
    assert is_valid_payment_amount(Decimal("500.00"), Decimal("1250.75"))
    assert not is_valid_payment_amount(Decimal("1250.76"), Decimal("1250.75"))


def test_card_validation() -> None:
    assert luhn_valid("4532015112830366")
    assert not luhn_valid("4532015112830367")
    assert valid_cvv("123")
    assert valid_cvv("1234")
    assert not valid_cvv("12")
    assert valid_expiry(12, 2027, today=date(2026, 5, 23))


def test_extracted_input_accepts_null_full_amount_flag() -> None:
    extracted = ExtractedInput.model_validate({"wants_full_amount": None})
    assert extracted.wants_full_amount is False
