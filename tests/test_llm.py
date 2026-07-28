import pytest

from src.pipeline.clients.llm import resolve_model


def test_resolve_model_explicit_wins() -> None:
    assert resolve_model("openai", "gpt-5") == "gpt-5"


def test_resolve_model_anthropic_default() -> None:
    assert resolve_model("anthropic", None) == "claude-sonnet-5"


def test_resolve_model_openai_requires_explicit_model() -> None:
    with pytest.raises(ValueError, match="--model is required"):
        resolve_model("openai", None)


def test_resolve_model_gemini_requires_explicit_model() -> None:
    with pytest.raises(ValueError, match="--model is required"):
        resolve_model("gemini", None)
