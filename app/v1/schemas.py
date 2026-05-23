from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class ConversationStep(StrEnum):
    NEED_ACCOUNT_ID = "need_account_id"
    NEED_IDENTITY = "need_identity"
    NEED_AMOUNT = "need_amount"
    NEED_CARD_DETAILS = "need_card_details"
    CLOSED = "closed"


class ExtractedInput(BaseModel):
    account_id: str | None = None
    full_name: str | None = None
    dob: str | None = None
    aadhaar_last4: str | None = None
    pincode: str | None = None
    amount: Decimal | None = None
    wants_full_amount: bool = False
    cardholder_name: str | None = None
    card_number: str | None = None
    cvv: str | None = None
    expiry_month: int | None = None
    expiry_year: int | None = None

    @field_validator("wants_full_amount", mode="before")
    @classmethod
    def default_wants_full_amount(cls, value: object) -> bool:
        return False if value is None else bool(value)


class Account(BaseModel):
    account_id: str
    full_name: str
    dob: str
    aadhaar_last4: str
    pincode: str
    balance: Decimal


class CardDetails(BaseModel):
    cardholder_name: str | None = None
    card_number: str | None = None
    cvv: str | None = None
    expiry_month: int | None = None
    expiry_year: int | None = None


class ConversationState(BaseModel):
    step: ConversationStep = ConversationStep.NEED_ACCOUNT_ID
    account: Account | None = None
    account_id: str | None = None
    full_name: str | None = None
    dob: str | None = None
    aadhaar_last4: str | None = None
    pincode: str | None = None
    amount: Decimal | None = None
    card: CardDetails = Field(default_factory=CardDetails)
    verified: bool = False
    verification_attempts: int = 0
    payment_attempts: int = 0
    closed_reason: str | None = None


class LookupAccountRequest(BaseModel):
    account_id: str


class PaymentCardPayload(BaseModel):
    cardholder_name: str
    card_number: str
    cvv: str
    expiry_month: int
    expiry_year: int


class PaymentMethodPayload(BaseModel):
    type: str = "card"
    card: PaymentCardPayload


class ProcessPaymentRequest(BaseModel):
    account_id: str
    amount: Decimal
    payment_method: PaymentMethodPayload


class PaymentResult(BaseModel):
    success: bool
    transaction_id: str | None = None
    error_code: str | None = None


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    message: str


class SessionResponse(BaseModel):
    session_id: str
