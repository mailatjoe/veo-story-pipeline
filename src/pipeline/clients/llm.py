from typing import Protocol

Provider = str  # "anthropic" | "openai" | "gemini"


class LLMClient(Protocol):
    def generate(self, system: str, user: str) -> str: ...


def resolve_model(provider: Provider, model: str | None) -> str:
    if model:
        return model
    if provider == "anthropic":
        from config.models import default_anthropic_model

        return default_anthropic_model()
    if provider == "gemini":
        from config.models import default_gemini_model

        return default_gemini_model()
    if provider == "openai":
        from config.models import default_openai_model

        return default_openai_model()
    raise ValueError(f"unknown provider: {provider!r}")


def build_client(
    provider: Provider,
    model: str,
    *,
    anthropic_api_key: str,
    openai_api_key: str,
    gemini_api_key: str,
) -> LLMClient:
    if provider == "anthropic":
        from src.pipeline.clients.claude import ClaudeClient

        return ClaudeClient(api_key=anthropic_api_key, model=model)
    if provider == "openai":
        from src.pipeline.clients.openai_text import OpenAIClient

        return OpenAIClient(api_key=openai_api_key, model=model)
    if provider == "gemini":
        from src.pipeline.clients.gemini_text import GeminiTextClient

        return GeminiTextClient(api_key=gemini_api_key, model=model)
    raise ValueError(f"unknown provider: {provider}")
