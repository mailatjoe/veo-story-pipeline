import json
import re
import uuid
from typing import Any

from config.models import gemini_image_model
from config.settings import settings
from src.pipeline import prompts
from src.pipeline.clients.gemini_image import GeminiImageClient
from src.pipeline.clients.llm import build_client
from src.pipeline.state import PipelineState
from src.ports.blob import LocalBlobStore
from src.store import repo

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)

# Reference-sheet views generated per character (§1: "4-6 reference images per character").
_REFERENCE_VIEWS = [
    "front-facing portrait, neutral expression, plain light-gray studio background",
    "three-quarter view portrait, neutral expression, plain light-gray studio background",
    "profile view, neutral expression, plain light-gray studio background",
    "full-body standing pose, neutral expression, plain light-gray studio background",
]


def _strip_fences(text: str) -> str:
    return _FENCE_RE.sub("", text).strip()


def _extract_characters(state: PipelineState) -> list[dict[str, str]]:
    client = build_client(
        state["provider"],
        state["model"],
        anthropic_api_key=settings.anthropic_api_key,
        openai_api_key=settings.openai_api_key,
        gemini_api_key=settings.gemini_api_key,
    )
    system = prompts.load("character_sheet.md")
    raw = client.generate(system, state["story"])
    parsed = json.loads(_strip_fences(raw))
    return list(parsed["characters"])


def characters_node(state: PipelineState) -> dict[str, Any]:
    run_id = state["run_id"]
    image_client = GeminiImageClient(
        api_key=settings.gemini_api_key, model=gemini_image_model()
    )
    blob_store = LocalBlobStore()

    characters = []
    with repo.SessionLocal() as session:
        run_uuid = uuid.UUID(run_id)
        for entry in _extract_characters(state):
            name = entry["name"]
            existing = repo.get_character(session, run_uuid, name)
            if existing is not None:
                characters.append(
                    {
                        "name": existing.name,
                        "canonical_description": existing.canonical_description,
                        "ref_uris": list(existing.ref_uris),
                    }
                )
                continue

            description = entry["canonical_description"]
            ref_uris = []
            for i, view in enumerate(_REFERENCE_VIEWS):
                image_bytes = image_client.generate_image(f"{description}. {view}.")
                uri = blob_store.write_bytes(
                    run_id, f"characters/{name}/{i}.png", image_bytes
                )
                ref_uris.append(uri)

            repo.save_character(session, run_uuid, name, description, ref_uris)
            characters.append(
                {"name": name, "canonical_description": description, "ref_uris": ref_uris}
            )

    return {"characters": characters}
