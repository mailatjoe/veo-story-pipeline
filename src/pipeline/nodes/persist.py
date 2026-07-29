import uuid
from typing import Any

from src.pipeline.state import PipelineState
from src.store import repo


def persist_plan_node(state: PipelineState) -> dict[str, Any]:
    run_uuid = uuid.UUID(state["run_id"])
    with repo.SessionLocal() as session:
        repo.ensure_run(session, run_uuid, state["brief"], state["provider"], state["model"])
        scenes = repo.ensure_scenes(session, run_uuid, state["scene_plan"])
        repo.update_run_status(session, run_uuid, "planned")

        shots = [
            {
                "id": str(scene.id),
                "seq": scene.seq,
                "shot_prompt": scene.shot_prompt,
                "continuity_note": scene.continuity_note,
                "keyframe_uri": scene.keyframe_uri,
            }
            for scene in scenes
        ]

    return {"scene_plan": {"shots": shots}}
