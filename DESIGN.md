# Design Document

## Architecture

The agent is split into deterministic flow control and narrow LLM extraction. `Agent.next()` delegates each turn to `PaymentCollectionService`, which owns all state transitions, API timing, verification, payment validation, retry limits, and user-facing responses.

Agno is used only in `app/v1/agents.py` to extract structured facts from natural-language user messages. The LLM does not decide when to call APIs, whether verification passed, or whether payment should proceed.

## Key Decisions

- Verification is strict and deterministic: exact full-name match plus exact DOB, Aadhaar last 4, or pincode.
- Sensitive account details are never shown to the user.
- Card numbers and CVVs are redacted from logs and only kept in memory for the active payment attempt.
- FastAPI sessions are in-memory because this is a take-home assignment and does not require multi-process persistence.
- Tests should mock LLM extraction and external payment APIs so evaluation is deterministic.

## Tradeoffs

- The state machine is explicit rather than fully autonomous. This is safer for payment collection and easier to test.
- The deterministic fallback parser handles common inputs even without an API key, but Agno improves messy extraction in real use.
- In-memory sessions are simple but would need Redis or a database for production scaling.

## Evaluation

Correctness means:

- APIs are called only after required validated inputs are available.
- Payment is never attempted before identity verification.
- Verification never exposes DOB, Aadhaar, or pincode from the account record.
- User-fixable errors prompt for corrected information.
- Terminal failures close cleanly.

The test suite covers happy path, verification failure, payment failure, zero balance, partial payment, out-of-order inputs, and API failure handling.

