"""The local model served by LM Studio through its OpenAI-compatible API."""

import httpx
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.core.exceptions import ConflictError
from app.settings.config import Settings

HELP = "Start the LM Studio server and load a model."


def available_model(settings: Settings) -> str:
    """The configured model, or the first chat model LM Studio reports."""
    try:
        response = httpx.get(f"{settings.llm_base_url}/models", timeout=3)
        response.raise_for_status()
        ids = [str(item["id"]) for item in response.json()["data"]]
    except httpx.HTTPError, KeyError, TypeError, ValueError:
        raise ConflictError(
            f"LM Studio is not reachable at {settings.llm_base_url}. {HELP}"
        ) from None
    if settings.llm_model:
        return settings.llm_model
    chat = [i for i in ids if "embed" not in i.lower()]
    if not chat:
        raise ConflictError(f"LM Studio has no model loaded. {HELP}")
    return next((i for i in chat if "qwen" in i.lower()), chat[0])


def make_chat_model(settings: Settings) -> ChatOpenAI:
    return ChatOpenAI(
        base_url=settings.llm_base_url,
        api_key=SecretStr("lm-studio"),  # LM Studio ignores it; the client requires one.
        model=available_model(settings),
        temperature=0,
        timeout=settings.llm_timeout_s,
        max_retries=1,
    )
