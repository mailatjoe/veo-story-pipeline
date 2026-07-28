import pytest

from src.pipeline.clients.llm import resolve_model


def test_resolve_model_explicit_wins() -> None:
    assert resolve_model("openai", "gpt-5") == "gpt-5"


def test_resolve_model_anthropic_default() -> None:
    assert resolve_model("anthropic", None) == "claude-sonnet-5"


def test_resolve_model_gemini_default() -> None:
    assert resolve_model("gemini", None) == "gemini-3.5-flash"


def test_resolve_model_openai_default() -> None:
    assert resolve_model("openai", None) == "gpt-5-nano"


def test_resolve_model_unknown_provider_raises() -> None:
    with pytest.raises(ValueError, match="unknown provider"):
        resolve_model("mistral", None)
