from typing import Any, NotRequired, TypedDict

from pydantic import BaseModel, Field


class Shot(BaseModel):
    seq: int
    shot_prompt: str
    continuity_note: str = ""


class ScenePlan(BaseModel):
    shots: list[Shot] = Field(default_factory=list)


class PipelineState(TypedDict):
    run_id: str
    brief: str
    provider: str
    model: str
    story: NotRequired[str]
    # ScenePlan.model_dump() — kept as a plain dict (not a BaseModel instance) so it round-trips
    # cleanly through the LangGraph checkpoint serializer. After persist_plan_node, each shot
    # dict also carries a persisted "id" (the Scene row's uuid, as a string).
    scene_plan: NotRequired[dict[str, Any]]
    gate1_decision: NotRequired[str]
    # [{"name": ..., "canonical_description": ..., "ref_uris": [...]}, ...]
    characters: NotRequired[list[dict[str, Any]]]
    gate2_decision: NotRequired[str]
