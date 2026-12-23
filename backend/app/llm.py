"""OpenAI-compatible LLM factory (Groq Free Tier default; supports Gemini, OpenAI, Ollama)."""

from functools import lru_cache

from langchain_openai import ChatOpenAI

from app.config import get_settings


@lru_cache(maxsize=2)
def get_llm(max_tokens: int = 700) -> ChatOpenAI:
    settings = get_settings()
    if not settings.has_llm_key:
        raise RuntimeError(
            "LLM_API_KEY is not configured. Copy .env.example to .env and add a free Groq key "
            "(https://console.groq.com/keys) or another OpenAI-compatible key."
        )
    return ChatOpenAI(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        max_tokens=max_tokens,
        timeout=45,
        max_retries=3,
    )
