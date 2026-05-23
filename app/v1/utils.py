from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
}


def normalize_digits(value: str | None) -> str | None:
    if not value:
        return None
    digits = "".join(ch for ch in value if ch.isdigit())
    return digits or None


def normalize_account_id(value: str | None) -> str | None:
    if not value:
        return None
    match = re.search(r"\bACC\s*-?\s*(\d{4,})\b", value, flags=re.IGNORECASE)
    if match:
        return f"ACC{match.group(1)}"
    compact = re.sub(r"[^A-Za-z0-9]", "", value).upper()
    if re.fullmatch(r"ACC\d{4,}", compact):
        return compact
    return None


def parse_date(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip().lower().replace(",", " ")
    text = re.sub(r"(\d+)(st|nd|rd|th)", r"\1", text)
    for pattern in (r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b",):
        match = re.search(pattern, text)
        if match:
            return _format_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    match = re.search(r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})\b", text)
    if match:
        year = _four_digit_year(int(match.group(3)))
        return _format_date(year, int(match.group(2)), int(match.group(1)))
    match = re.search(r"\b(\d{1,2})\s+([a-z]+)\s+(\d{2,4})\b", text)
    if match and match.group(2) in MONTHS:
        return _format_date(
            _four_digit_year(int(match.group(3))), MONTHS[match.group(2)], int(match.group(1))
        )
    match = re.search(r"\b([a-z]+)\s+(\d{1,2})\s+(\d{2,4})\b", text)
    if match and match.group(1) in MONTHS:
        return _format_date(
            _four_digit_year(int(match.group(3))), MONTHS[match.group(1)], int(match.group(2))
        )
    return None


def _four_digit_year(year: int) -> int:
    if year >= 100:
        return year
    return 2000 + year if year <= 29 else 1900 + year


def _format_date(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def parse_amount(value: str | None) -> Decimal | None:
    if not value:
        return None
    text = value.lower().replace(",", "")
    match = re.search(r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)", text)
    if match:
        return Decimal(match.group(1)).quantize(Decimal("0.01"))
    match = re.search(r"\b(a|one|two|three|four|five|six|seven|eight|nine)?\s*thousand\b", text)
    if match:
        prefix = match.group(1)
        multiplier = 1 if prefix in (None, "a") else NUMBER_WORDS[prefix]
        return Decimal(multiplier * 1000).quantize(Decimal("0.01"))
    return None


def decimal_has_max_two_places(value: Decimal) -> bool:
    exponent = value.as_tuple().exponent
    return isinstance(exponent, int) and exponent >= -2


def is_valid_payment_amount(amount: Decimal, balance: Decimal) -> bool:
    return amount > 0 and decimal_has_max_two_places(amount) and amount <= balance


def normalize_card_number(value: str | None) -> str | None:
    return normalize_digits(value)


def luhn_valid(card_number: str) -> bool:
    if not card_number.isdigit() or not 12 <= len(card_number) <= 19:
        return False
    total = 0
    reverse_digits = card_number[::-1]
    for index, character in enumerate(reverse_digits):
        digit = int(character)
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def valid_cvv(cvv: str | None) -> bool:
    return bool(cvv and cvv.isdigit() and len(cvv) in (3, 4))


def valid_expiry(month: int | None, year: int | None, today: date | None = None) -> bool:
    if month is None or year is None or not 1 <= month <= 12:
        return False
    today = today or date.today()
    if year < today.year:
        return False
    if year == today.year and month < today.month:
        return False
    return True


def extract_basic_facts(text: str) -> dict[str, object]:
    facts: dict[str, object] = {}
    account_id = normalize_account_id(text)
    if account_id:
        facts["account_id"] = account_id
    dob = parse_date(text)
    if dob:
        facts["dob"] = dob
    full_amount_pattern = (
        r"\b(full\s+amount|clear\s+(?:the\s+)?(?:balance|amount)|pay\s+all)\b"
    )
    if re.search(full_amount_pattern, text, re.I):
        facts["wants_full_amount"] = True
    amount = None if _looks_like_card_detail_turn(text) else parse_amount(text)
    if amount:
        facts["amount"] = amount
    aadhaar_match = re.search(r"(?:aadhaar|aadhar)[^\d]*(\d(?:\D*\d){3})", text, re.I)
    if aadhaar_match:
        aadhaar_digits = normalize_digits(aadhaar_match.group(1))
        if aadhaar_digits:
            facts["aadhaar_last4"] = aadhaar_digits[-4:]
    pincode_match = re.search(r"(?:pin\s*code|pincode|postal)[^\d]*(\d(?:\D*\d){5})", text, re.I)
    if pincode_match:
        pincode_digits = normalize_digits(pincode_match.group(1))
        if pincode_digits:
            facts["pincode"] = pincode_digits[-6:]
    card_match = re.search(
        r"(?:card\s*(?:number)?\s*(?:is)?|number\s*(?:is)?)\D*((?:\d[ -]?){12,19})(?=\D|$)",
        text,
        re.I,
    )
    if card_match:
        facts["card_number"] = normalize_digits(card_match.group(1))
    cardholder_match = re.search(
        r"\bcardholder(?:\s+name)?\s+(?:is\s+)?"
        r"([A-Za-z][A-Za-z .'-]+?)(?=\s+card\b|\s+expiry\b|\s+cvv\b|$)",
        text,
        re.I,
    )
    if cardholder_match:
        facts["cardholder_name"] = cardholder_match.group(1).strip()
    number_word = r"(?:one|two|three|four|five|six|seven|eight|nine|zero)"
    cvv_match = re.search(
        rf"cvv\D*((?:\d\D*){{3,4}}|{number_word}\s+{number_word}\s+"
        rf"{number_word}(?:\s+{number_word})?)",
        text,
        re.I,
    )
    if cvv_match:
        facts["cvv"] = _words_or_digits_to_digits(cvv_match.group(1))
    expiry = extract_expiry(text)
    if expiry:
        facts["expiry_month"], facts["expiry_year"] = expiry
    return facts


def _looks_like_card_detail_turn(text: str) -> bool:
    return bool(re.search(r"\b(cardholder|card\s+number|card\b|cvv|expiry|expires)\b", text, re.I))


def extract_expiry(text: str) -> tuple[int, int] | None:
    lowered = text.lower()
    match = re.search(r"\b(?:exp(?:iry|ires)?\D*)?(\d{1,2})\s*/\s*(\d{2,4})\b", lowered)
    if match:
        return int(match.group(1)), _four_digit_year(int(match.group(2)))
    for name, month in MONTHS.items():
        match = re.search(rf"\b(?:expires|expiry)?\s*{name}\s+(\d{{2,4}})\b", lowered)
        if match:
            return month, _four_digit_year(int(match.group(1)))
    return None


def _words_or_digits_to_digits(value: str) -> str | None:
    digits = normalize_digits(value)
    if digits:
        return digits
    words = re.findall(r"zero|one|two|three|four|five|six|seven|eight|nine", value.lower())
    if words:
        return "".join(str(NUMBER_WORDS[word]) for word in words)
    return None


def decimal_from_api(value: object) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid decimal value: {value}") from exc
