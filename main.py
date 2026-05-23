from __future__ import annotations

import sys
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException

from agent import Agent
from app.v1.schemas import ChatRequest, ChatResponse, SessionResponse

app = FastAPI(title="Payment Collection Agent")
sessions: dict[str, Agent] = {}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/session", response_model=SessionResponse)
def create_session() -> SessionResponse:
    session_id = str(uuid4())
    sessions[session_id] = Agent()
    return SessionResponse(session_id=session_id)


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    agent = sessions.get(request.session_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Unknown session_id")
    return ChatResponse(message=agent.next(request.message)["message"])


def build_gradio_app() -> Any:
    import gradio as gr

    with gr.Blocks(title="Payment Collection Agent") as demo:
        chatbot = gr.Chatbot(height=520)
        message = gr.Textbox(placeholder="Type your message...", show_label=False)
        state = gr.State(None)

        def ensure_session(session_id: str | None) -> str:
            if session_id and session_id in sessions:
                return session_id
            new_session_id = str(uuid4())
            sessions[new_session_id] = Agent()
            return new_session_id

        def respond(
            user_message: str, history: list[dict[str, str]], session_id: str | None
        ) -> tuple[list[dict[str, str]], str, str]:
            if not user_message.strip():
                return history, "", ensure_session(session_id)
            session_id = ensure_session(session_id)
            agent = sessions[session_id]
            result = agent.next(user_message)["message"]
            history = [
                *history,
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": result},
            ]
            return history, "", session_id

        message.submit(respond, [message, chatbot, state], [chatbot, message, state])
    return demo


if "pytest" not in sys.modules:
    import gradio as gr

    app = gr.mount_gradio_app(app, build_gradio_app(), path="/")
