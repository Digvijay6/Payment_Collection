from __future__ import annotations

from decimal import Decimal

import httpx

from app.core.config import get_settings
from app.core.logger import get_logger
from app.v1 import tools
from app.v1.agents import extract_user_input
from app.v1.schemas import (
    ConversationState,
    ConversationStep,
    ExtractedInput,
    PaymentCardPayload,
    PaymentMethodPayload,
    ProcessPaymentRequest,
)
from app.v1.utils import (
    is_valid_payment_amount,
    luhn_valid,
    normalize_account_id,
    normalize_card_number,
    normalize_digits,
    valid_cvv,
    valid_expiry,
)

logger = get_logger(__name__)


class PaymentCollectionService:
    def __init__(self) -> None:
        self.state = ConversationState()

    async def next_message(self, user_input: str) -> str:
        if self.state.step == ConversationStep.CLOSED:
            return "This conversation is closed. Please start a new session if you need more help."

        extracted = await extract_user_input(user_input)
        self._merge_extracted(extracted)
        self._merge_account_aware_facts(user_input)

        if self.state.step == ConversationStep.NEED_ACCOUNT_ID:
            return await self._handle_account_lookup()
        if self.state.step == ConversationStep.NEED_IDENTITY:
            return self._handle_verification()
        if self.state.step == ConversationStep.NEED_AMOUNT:
            return self._handle_amount()
        if self.state.step == ConversationStep.NEED_CARD_DETAILS:
            return await self._handle_payment()
        return "This conversation is closed. Please start a new session if you need more help."

    def _merge_extracted(self, extracted: ExtractedInput) -> None:
        if extracted.account_id:
            self.state.account_id = (
                normalize_account_id(extracted.account_id) or extracted.account_id
            )
        if extracted.full_name:
            self.state.full_name = extracted.full_name.strip()
        if extracted.dob:
            self.state.dob = extracted.dob
        if extracted.aadhaar_last4:
            digits = normalize_digits(extracted.aadhaar_last4)
            if digits:
                self.state.aadhaar_last4 = digits[-4:]
        if extracted.pincode:
            digits = normalize_digits(extracted.pincode)
            if digits:
                self.state.pincode = digits[-6:]
        if extracted.wants_full_amount and self.state.account:
            self.state.amount = self.state.account.balance
        elif extracted.amount is not None:
            self.state.amount = extracted.amount
        card = self.state.card
        if extracted.cardholder_name:
            card.cardholder_name = extracted.cardholder_name.strip()
        if extracted.card_number:
            card.card_number = normalize_card_number(extracted.card_number)
        if extracted.cvv:
            card.cvv = normalize_digits(extracted.cvv)
        if extracted.expiry_month:
            card.expiry_month = extracted.expiry_month
        if extracted.expiry_year:
            card.expiry_year = extracted.expiry_year

    def _merge_account_aware_facts(self, user_input: str) -> None:
        account = self.state.account
        if account is None:
            return
        if self.state.full_name is None and account.full_name in user_input:
            self.state.full_name = account.full_name

    async def _handle_account_lookup(self) -> str:
        if not self.state.account_id:
            return "Hello! Please share your account ID to get started."
        try:
            self.state.account = await tools.lookup_account(self.state.account_id)
        except tools.AccountNotFoundError:
            self.state.account_id = None
            return "I could not find that account. Please check the account ID and send it again."
        except (tools.PaymentApiError, httpx.HTTPError) as exc:
            logger.warning("Account lookup failed: %s", exc)
            return "I could not reach the account lookup service right now. Please try again."

        self.state.step = ConversationStep.NEED_IDENTITY
        return self._handle_verification()

    def _handle_verification(self) -> str:
        if self.state.account is None:
            self.state.step = ConversationStep.NEED_ACCOUNT_ID
            return "Please share your account ID to get started."

        if not self._has_identity_attempt():
            return (
                "Got it. Please confirm your full legal name and either your date of birth, "
                "Aadhaar last 4, or pincode."
            )

        if self._is_verified():
            self.state.verified = True
            self.state.step = ConversationStep.NEED_AMOUNT
            balance = self._money(self.state.account.balance)
            if self.state.account.balance == Decimal("0"):
                self.state.step = ConversationStep.CLOSED
                self.state.closed_reason = "zero_balance"
                return (
                    f"Identity verified. Your outstanding balance is {balance}, so no payment "
                    "is due. Thank you."
                )
            return (
                f"Identity verified. Your outstanding balance is {balance}. How much would "
                "you like to pay today?"
            )

        self.state.verification_attempts += 1
        if self.state.verification_attempts >= get_settings().max_verification_attempts:
            self.state.step = ConversationStep.CLOSED
            self.state.closed_reason = "verification_failed"
            return (
                "I could not verify your identity after multiple attempts, so I cannot "
                "continue with payment collection."
            )
        return (
            "I could not verify those details. Please provide your full legal name and one "
            "matching detail: date of birth, Aadhaar last 4, or pincode."
        )

    def _handle_amount(self) -> str:
        if self.state.account is None or not self.state.verified:
            self.state.step = ConversationStep.NEED_IDENTITY
            return "I need to verify your identity before discussing payment."
        if self.state.amount is None:
            return (
                f"Your outstanding balance is {self._money(self.state.account.balance)}. "
                "How much would you like to pay today?"
            )
        if not is_valid_payment_amount(self.state.amount, self.state.account.balance):
            self.state.amount = None
            return (
                "Please enter a payment amount greater than zero and no more than your "
                "outstanding balance."
            )
        self.state.step = ConversationStep.NEED_CARD_DETAILS
        return self._missing_card_message()

    async def _handle_payment(self) -> str:
        if self.state.account is None or self.state.amount is None:
            self.state.step = ConversationStep.NEED_AMOUNT
            return self._handle_amount()
        missing_message = self._missing_card_message()
        if missing_message:
            return missing_message

        card = self.state.card
        assert card.cardholder_name and card.card_number and card.cvv
        assert card.expiry_month is not None and card.expiry_year is not None

        if not luhn_valid(card.card_number):
            self._count_payment_failure()
            card.card_number = None
            return self._payment_retry_or_close(
                "That card number does not look valid. Please send the card number again."
            )
        if not valid_cvv(card.cvv):
            self._count_payment_failure()
            card.cvv = None
            return self._payment_retry_or_close("That CVV is not valid. Please send the CVV again.")
        if not valid_expiry(card.expiry_month, card.expiry_year):
            self._count_payment_failure()
            card.expiry_month = None
            card.expiry_year = None
            return self._payment_retry_or_close(
                "That expiry date is invalid or expired. Please send the expiry again."
            )

        payload = ProcessPaymentRequest(
            account_id=self.state.account.account_id,
            amount=self.state.amount,
            payment_method=PaymentMethodPayload(
                card=PaymentCardPayload(
                    cardholder_name=card.cardholder_name,
                    card_number=card.card_number,
                    cvv=card.cvv,
                    expiry_month=card.expiry_month,
                    expiry_year=card.expiry_year,
                )
            ),
        )
        try:
            result = await tools.process_payment(payload)
        except (tools.PaymentApiError, httpx.HTTPError) as exc:
            logger.warning("Payment API failed: %s", exc)
            return "I could not reach the payment service right now. Please try again."

        if result.success:
            self.state.step = ConversationStep.CLOSED
            self.state.closed_reason = "paid"
            return f"Payment successful. Your transaction ID is {result.transaction_id}. Thank you."

        self._count_payment_failure()
        self._clear_failed_payment_field(result.error_code)
        return self._payment_retry_or_close(_payment_error_message(result.error_code))

    def _missing_card_message(self) -> str:
        card = self.state.card
        missing: list[str] = []
        if not card.cardholder_name:
            missing.append("cardholder name")
        if not card.card_number:
            missing.append("card number")
        if not card.cvv:
            missing.append("CVV")
        if card.expiry_month is None or card.expiry_year is None:
            missing.append("expiry date")
        if not missing:
            return ""
        return f"Please provide your {' ,'.join(missing)} to process the payment."

    def _has_identity_attempt(self) -> bool:
        return bool(
            self.state.full_name
            or self.state.dob
            or self.state.aadhaar_last4
            or self.state.pincode
        )

    def _is_verified(self) -> bool:
        account = self.state.account
        if account is None or self.state.full_name != account.full_name:
            return False
        return (
            self.state.dob == account.dob
            or self.state.aadhaar_last4 == account.aadhaar_last4
            or self.state.pincode == account.pincode
        )

    def _count_payment_failure(self) -> None:
        self.state.payment_attempts += 1

    def _payment_retry_or_close(self, message: str) -> str:
        if self.state.payment_attempts >= get_settings().max_payment_attempts:
            self.state.step = ConversationStep.CLOSED
            self.state.closed_reason = "payment_failed"
            return f"{message} I cannot continue after multiple failed payment attempts."
        return message

    def _clear_failed_payment_field(self, error_code: str | None) -> None:
        card = self.state.card
        if error_code == "invalid_card":
            card.card_number = None
        elif error_code == "invalid_cvv":
            card.cvv = None
        elif error_code == "invalid_expiry":
            card.expiry_month = None
            card.expiry_year = None
        elif error_code in {"invalid_amount", "insufficient_balance"}:
            self.state.amount = None
            self.state.step = ConversationStep.NEED_AMOUNT

    @staticmethod
    def _money(amount: Decimal) -> str:
        return f"₹{amount:,.2f}"


def _payment_error_message(error_code: str | None) -> str:
    messages = {
        "invalid_amount": "That payment amount is invalid. Please enter a valid amount.",
        "insufficient_balance": (
            "That amount is above the outstanding balance. Please enter a lower amount."
        ),
        "invalid_card": "The card number was rejected. Please send a valid card number.",
        "invalid_cvv": "The CVV was rejected. Please send a valid CVV.",
        "invalid_expiry": "The expiry date was rejected. Please send a valid expiry date.",
    }
    return messages.get(error_code or "", "The payment could not be processed. Please try again.")
