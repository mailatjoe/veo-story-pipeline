import uuid

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.pipeline.graph import build_graph
from src.ports.blob import LocalBlobStore
from src.store.models import Base

FENCED_PLAN = """```json
{
  "shots": [
    {"seq": 1, "shot_prompt": "p1", "continuity_note": ""},
    {"seq": 2, "shot_prompt": "p2", "continuity_note": "c2"}
  ]
}
```"""

FENCED_CHARACTERS = """```json
{"characters": [{"name": "Kai", "canonical_description": "a weathered lighthouse keeper"}]}
```"""


class _FakeTextClient:
    def __init__(self, response: str) -> None:
        self._response = response

    def generate(self, system: str, user: str) -> str:
        return self._response


class _FakeImageClient:
    def __init__(self, api_key: str, model: str) -> None:
        pass

    def generate_image(self, prompt: str, *, reference_images: list[bytes] | None = None) -> bytes:
        return b"fake-image-bytes"


@pytest.fixture(autouse=True)
def _stub_pipeline(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setattr(
        "src.pipeline.nodes.story.build_client",
        lambda *a, **k: _FakeTextClient("A short story."),
    )
    monkeypatch.setattr(
        "src.pipeline.nodes.scenes.build_client",
        lambda *a, **k: _FakeTextClient(FENCED_PLAN),
    )
    monkeypatch.setattr(
        "src.pipeline.nodes.characters.build_client",
        lambda *a, **k: _FakeTextClient(FENCED_CHARACTERS),
    )
    monkeypatch.setattr("src.pipeline.nodes.characters.GeminiImageClient", _FakeImageClient)
    monkeypatch.setattr("src.pipeline.nodes.keyframes.GeminiImageClient", _FakeImageClient)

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


def _initial_state() -> dict[str, str]:
    return {
        "run_id": str(uuid.uuid4()),
        "brief": "a brief",
        "provider": "anthropic",
        "model": "claude-sonnet-5",
    }


def test_gate1_interrupts_with_scene_plan() -> None:
    graph = build_graph(MemorySaver())
    cfg = {"configurable": {"thread_id": "t-approve"}}

    result = graph.invoke(_initial_state(), cfg)

    assert "__interrupt__" in result
    plan = result["__interrupt__"][0].value["scene_plan"]
    assert [s["seq"] for s in plan["shots"]] == [1, 2]


def test_full_pipeline_gate1_and_gate2_approve() -> None:
    graph = build_graph(MemorySaver())
    cfg = {"configurable": {"thread_id": "t-full"}}

    result = graph.invoke(_initial_state(), cfg)
    assert "__interrupt__" in result
    assert "characters" not in result["__interrupt__"][0].value  # gate1, not gate2

    result = graph.invoke(Command(resume="approve"), cfg)  # gate1 -> persist -> ... -> gate2
    assert "__interrupt__" in result
    gate2_payload = result["__interrupt__"][0].value
    assert gate2_payload["characters"][0]["name"] == "Kai"
    assert len(gate2_payload["characters"][0]["ref_uris"]) == 4
    assert all(shot["keyframe_uri"] for shot in gate2_payload["scene_plan"]["shots"])

    final = graph.invoke(Command(resume="approve"), cfg)
    assert "__interrupt__" not in final
    assert final["gate2_decision"] == "approve"


def test_gate1_regenerate_loops_back_to_scenes() -> None:
    graph = build_graph(MemorySaver())
    cfg = {"configurable": {"thread_id": "t-regenerate"}}

    graph.invoke(_initial_state(), cfg)
    looped = graph.invoke(Command(resume="regenerate"), cfg)

    assert "__interrupt__" in looped
    assert "characters" not in looped["__interrupt__"][0].value

    final = graph.invoke(Command(resume="approve"), cfg)
    assert "__interrupt__" in final  # now at gate2
