import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.pipeline.nodes.characters import characters_node
from src.pipeline.nodes.keyframes import keyframes_node
from src.pipeline.nodes.persist import persist_plan_node
from src.pipeline.state import PipelineState
from src.ports.blob import LocalBlobStore
from src.store.models import Base

FENCED_CHARACTERS = """```json
{"characters": [{"name": "Kai", "canonical_description": "a weathered lighthouse keeper"}]}
```"""


class _FakeTextClient:
    def __init__(self, response: str) -> None:
        self._response = response

    def generate(self, system: str, user: str) -> str:
        return self._response


class _CountingImageClient:
    calls = 0

    def __init__(self, api_key: str, model: str) -> None:
        pass

    def generate_image(self, prompt: str, *, reference_images: list[bytes] | None = None) -> bytes:
        type(self).calls += 1
        return b"fake-image-bytes"


@pytest.fixture(autouse=True)
def _stub(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    _CountingImageClient.calls = 0
    monkeypatch.setattr(
        "src.pipeline.nodes.characters.build_client",
        lambda *a, **k: _FakeTextClient(FENCED_CHARACTERS),
    )
    monkeypatch.setattr("src.pipeline.nodes.characters.GeminiImageClient", _CountingImageClient)
    monkeypatch.setattr("src.pipeline.nodes.keyframes.GeminiImageClient", _CountingImageClient)

    blob_root = tmp_path / "runs"
    monkeypatch.setattr(
        "src.pipeline.nodes.characters.LocalBlobStore", lambda: LocalBlobStore(root=blob_root)
    )
    monkeypatch.setattr(
        "src.pipeline.nodes.keyframes.LocalBlobStore", lambda: LocalBlobStore(root=blob_root)
    )

    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(engine)
    monkeypatch.setattr("src.store.repo.SessionLocal", sessionmaker(bind=engine))


def _persisted_state() -> PipelineState:
    state: PipelineState = {
        "run_id": str(uuid.uuid4()),
        "brief": "a brief",
        "provider": "anthropic",
        "model": "claude-sonnet-5",
        "story": "A lighthouse keeper finds a message in a bottle.",
        "scene_plan": {
            "shots": [
                {"seq": 1, "shot_prompt": "p1", "continuity_note": ""},
                {"seq": 2, "shot_prompt": "p2", "continuity_note": "c2"},
            ]
        },
    }
    persisted = persist_plan_node(state)
    state.update(persisted)  # type: ignore[typeddict-item]
    return state


def test_characters_node_generates_four_refs_per_character() -> None:
    state = _persisted_state()
    result = characters_node(state)
    characters = result["characters"]
    assert characters[0]["name"] == "Kai"
    assert len(characters[0]["ref_uris"]) == 4
    assert _CountingImageClient.calls == 4


def test_characters_node_is_idempotent_on_rerun() -> None:
    state = _persisted_state()
    characters_node(state)
    assert _CountingImageClient.calls == 4

    # Re-running the same run's characters step must not regenerate existing refs.
    characters_node(state)
    assert _CountingImageClient.calls == 4


def test_keyframes_node_generates_one_image_per_shot() -> None:
    state = _persisted_state()
    state.update(characters_node(state))  # type: ignore[typeddict-item]
    _CountingImageClient.calls = 0  # isolate keyframe generations from character ones

    result = keyframes_node(state)
    shots = result["scene_plan"]["shots"]
    assert all(shot["keyframe_uri"] for shot in shots)
    assert _CountingImageClient.calls == 2


def test_keyframes_node_is_idempotent_on_rerun() -> None:
    state = _persisted_state()
    state.update(characters_node(state))  # type: ignore[typeddict-item]
    _CountingImageClient.calls = 0

    keyframes_node(state)
    assert _CountingImageClient.calls == 2

    # Re-running keyframes for a run that already has keyframe_uris must spend nothing.
    keyframes_node(state)
    assert _CountingImageClient.calls == 2
