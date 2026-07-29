import uuid
from typing import Any

from config.models import gemini_image_model
from config.settings import settings
from src.pipeline.clients.gemini_image import GeminiImageClient
from src.pipeline.state import PipelineState
from src.ports.blob import LocalBlobStore
from src.store import repo


def keyframes_node(state: PipelineState) -> dict[str, Any]:
    run_id = state["run_id"]
    run_uuid = uuid.UUID(run_id)
    image_client = GeminiImageClient(
        api_key=settings.gemini_api_key, model=gemini_image_model()
    )
    blob_store = LocalBlobStore()

    character_refs = [
        blob_store.read_bytes(character["ref_uris"][0])
        for character in state.get("characters", [])
        if character["ref_uris"]
    ]

    shots = []
    with repo.SessionLocal() as session:
        scenes = repo.get_scenes(session, run_uuid)
        for scene in scenes:
            if scene.keyframe_uri is None:
                prompt = scene.shot_prompt
                if scene.continuity_note:
                    prompt = f"{prompt} Continuity: {scene.continuity_note}"
                image_bytes = image_client.generate_image(
                    prompt, reference_images=character_refs
                )
                uri = blob_store.write_bytes(
                    run_id, f"keyframes/{scene.seq}.png", image_bytes
                )
                repo.set_keyframe_uri(session, scene.id, uri)

        scenes = repo.get_scenes(session, run_uuid)
        for scene in scenes:
            shots.append(
                {
                    "id": str(scene.id),
                    "seq": scene.seq,
                    "shot_prompt": scene.shot_prompt,
                    "continuity_note": scene.continuity_note,
                    "keyframe_uri": scene.keyframe_uri,
                }
            )

    return {"scene_plan": {"shots": shots}}
