from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_MODELS_PATH = Path(__file__).parent / "models.yaml"


@lru_cache
def load_model_catalog() -> dict[str, Any]:
    return yaml.safe_load(_MODELS_PATH.read_text())


def default_anthropic_model() -> str:
    return str(load_model_catalog()["anthropic"]["default_model"])


def default_gemini_model() -> str:
    return str(load_model_catalog()["gemini"]["default_model"])


def default_openai_model() -> str:
    return str(load_model_catalog()["openai"]["default_model"])


def gemini_image_model() -> str:
    return str(load_model_catalog()["gemini_image"]["model"])
