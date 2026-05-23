from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.core.logger import get_logger
from app.v1.schemas import ExtractedInput
from app.v1.utils import extract_basic_facts

logger = get_logger(__name__)


def _read_prompt() -> str:
    return Path("app/core/prompts_and_instructions/extraction.md").read_text(encoding="utf-8")


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=4), reraise=True)
async def extract_user_input(user_input: str) -> ExtractedInput:
    start = time.time()
    try:
        extracted = await _extract_with_agno(user_input)
    except Exception as exc:
        logger.warning("LLM extraction failed, using deterministic fallback: %s", exc)
        extracted = ExtractedInput()
    fallback = extract_basic_facts(user_input)
    data = extracted.model_dump()
    for key, value in fallback.items():
        if data.get(key) in (None, False):
            data[key] = value
    result = ExtractedInput.model_validate(data)
    logger.info("extract_user_input | %.2fs", time.time() - start)
    return result


async def _extract_with_agno(user_input: str) -> ExtractedInput:
    model_id = _configured_model_id()
    if not _has_key_for_provider(model_id):
        return ExtractedInput()

    from agno.agent import Agent as AgnoAgent

    model = _build_model(model_id)
    agent = AgnoAgent(
        model=model,
        instructions=_read_prompt(),
        output_schema=ExtractedInput,
        markdown=False,
    )
    response = await agent.arun(user_input)
    content: Any = getattr(response, "content", response)
    if isinstance(content, ExtractedInput):
        return content
    if isinstance(content, dict):
        return ExtractedInput.model_validate(content)
    if isinstance(content, str):
        return ExtractedInput.model_validate(json.loads(content))
    return ExtractedInput()


def _build_model(model_id: str) -> Any:
    settings = get_settings()
    provider, _, raw_id = model_id.partition(":")
    if provider == "openai":
        from agno.models.openai import OpenAIChat

        return OpenAIChat(
            id=raw_id or model_id,
            api_key=settings.openai_api_key,
        )
    if provider in {"google", "gemini"}:
        from agno.models.google import Gemini

        return Gemini(
            id=raw_id or model_id,
            api_key=settings.google_api_key,
        )
    raise ValueError(f"Unsupported LLM_MODEL provider: {provider}")


def _configured_model_id() -> str:
    settings = get_settings()
    if ":" in settings.llm_model:
        return settings.llm_model
    return f"{settings.llm_provider}:{settings.llm_model}"


def _has_key_for_provider(model_id: str) -> bool:
    settings = get_settings()
    provider = model_id.partition(":")[0]
    if provider == "openai":
        return bool(settings.openai_api_key)
    if provider in {"google", "gemini"}:
        return bool(settings.google_api_key)
    return False
