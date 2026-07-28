import json
import re
from typing import Any

from config.settings import settings
from src.pipeline import prompts
from src.pipeline.clients.llm import build_client
from src.pipeline.state import PipelineState, ScenePlan

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _strip_fences(text: str) -> str:
    return _FENCE_RE.sub("", text).strip()


def scenes_node(state: PipelineState) -> dict[str, dict[str, Any]]:
    client = build_client(
        state["provider"],
        state["model"],
        anthropic_api_key=settings.anthropic_api_key,
        openai_api_key=settings.openai_api_key,
        gemini_api_key=settings.gemini_api_key,
    )
    system = prompts.load("scene_breakdown.md")
    raw = client.generate(system, state["story"])
    plan = ScenePlan.model_validate(json.loads(_strip_fences(raw)))
    return {"scene_plan": plan.model_dump()}
