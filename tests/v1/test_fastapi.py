from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.v1.schemas import ChatRequest
from main import chat, create_session, health


def test_health() -> None:
    assert health() == {"status": "ok"}


def test_session_and_unknown_chat() -> None:
    session = create_session()
    assert session.session_id
    with pytest.raises(HTTPException) as exc:
        chat(ChatRequest(session_id="missing", message="hi"))
    assert exc.value.status_code == 404
