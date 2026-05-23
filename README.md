# Payment Collection AI Agent

Conversational payment collection agent with the required `Agent.next()` interface, FastAPI API, Gradio UI, Agno-based structured extraction, and Docker support.

## Setup

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Set either `OPENAI_API_KEY` or `GOOGLE_API_KEY` in `.env`.

Model switching is controlled by:

```bash
LLM_PROVIDER=openai
LLM_MODEL=openai:gpt-5-mini
```

or:

```bash
LLM_PROVIDER=gemini
LLM_MODEL=google:gemini-2.0-flash-001
```

## Run Locally

```bash
source .venv/bin/activate
uvicorn main:app --reload
```

- Gradio UI: `http://localhost:8000/`
- Health: `http://localhost:8000/health`

Create a chat session:

```bash
curl -X POST http://localhost:8000/api/session
```

Send a turn:

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id":"SESSION_ID","message":"my account id is ACC1001"}'
```

## Docker

```bash
docker compose up --build
```

Open `http://localhost:8000/`.

## Required Evaluator Interface

```python
from agent import Agent

agent = Agent()
print(agent.next("Hi"))
```

## Sample Conversations

Successful flow:

```text
User: Hi
Agent: Hello! Please share your account ID to get started.
User: yeah my account number is ACC1001 I think
Agent: Got it. Please confirm your full legal name and either your date of birth, Aadhaar last 4, or pincode.
User: my name is Nithin Jain and I was born on 14th May 1990
Agent: Identity verified. Your outstanding balance is ₹1,250.75. How much would you like to pay today?
User: clear the full amount
Agent: Please provide your cardholder name, card number, CVV, expiry date to process the payment.
User: cardholder Nithin Jain card 4532 0151 1283 0366 expiry 12/2027 cvv 123
Agent: Payment successful. Your transaction ID is txn_.... Thank you.
```

Verification failure with retry limit:

```text
User: ACC1001
Agent: Got it. Please confirm your full legal name and either your date of birth, Aadhaar last 4, or pincode.
User: Wrong Name, DOB 1990-05-14
Agent: I could not verify those details. Please provide your full legal name and one matching detail: date of birth, Aadhaar last 4, or pincode.
User: Wrong Name, Aadhaar 4321
Agent: I could not verify those details. Please provide your full legal name and one matching detail: date of birth, Aadhaar last 4, or pincode.
User: Wrong Name, pincode 400001
Agent: I could not verify your identity after multiple attempts, so I cannot continue with payment collection.
```

Payment failure:

```text
User: ACC1001
Agent: Got it. Please confirm your full legal name and either your date of birth, Aadhaar last 4, or pincode.
User: Nithin Jain, DOB 1990-05-14
Agent: Identity verified. Your outstanding balance is ₹1,250.75. How much would you like to pay today?
User: pay 500
Agent: Please provide your cardholder name, card number, CVV, expiry date to process the payment.
User: cardholder Nithin Jain card 4111111111111110 expiry 12/2027 cvv 123
Agent: That card number does not look valid. Please send the card number again.
```

Edge case, leap-day DOB:

```text
User: ACC1004
Agent: Got it. Please confirm your full legal name and either your date of birth, Aadhaar last 4, or pincode.
User: Rahul Mehta, I was born on 29 Feb 1988
Agent: Identity verified. Your outstanding balance is ₹3,200.50. How much would you like to pay today?
```

Suggested screenshots for submission:

```text
1. Gradio UI happy path through successful payment.
2. Gradio UI verification failure after retry limit.
3. Gradio UI invalid card/payment failure.
4. Terminal showing pytest, ruff, and mypy passing.
```

## Tests

Run the automated checks from the virtualenv:

```bash
source .venv/bin/activate
pytest -x
ruff check app/ agent.py main.py scripts/ tests/
mypy app/ agent.py main.py
```

Manual smoke test for the required evaluator interface:

```bash
source .venv/bin/activate
python - <<'PY'
from agent import Agent

agent = Agent()
print(agent.next("Hi"))
print(agent.next("my account id is ACC1001"))
PY
```

Manual API test:

```bash
source .venv/bin/activate
uvicorn main:app --reload
```

In another terminal:

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/api/session
```

Use the returned `session_id`:

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id":"SESSION_ID","message":"Hi"}'
```

Manual UI test:

```text
Open http://localhost:8000/ and chat through the Gradio interface.
```
