import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from src.pipeline.graph import build_graph

FENCED_PLAN = """```json
{
  "shots": [
    {"seq": 1, "shot_prompt": "p1", "continuity_note": ""},
    {"seq": 2, "shot_prompt": "p2", "continuity_note": "c2"}
  ]
}
```"""


class _FakeClient:
    def __init__(self, response: str) -> None:
        self._response = response

    def generate(self, system: str, user: str) -> str:
        return self._response


@pytest.fixture(autouse=True)
def _stub_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "src.pipeline.nodes.story.build_client",
        lambda *a, **k: _FakeClient("A short story."),
    )
    monkeypatch.setattr(
        "src.pipeline.nodes.scenes.build_client",
        lambda *a, **k: _FakeClient(FENCED_PLAN),
    )


def _initial_state() -> dict[str, str]:
    return {
        "run_id": "r1",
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


def test_gate1_approve_persists_final_state() -> None:
    graph = build_graph(MemorySaver())
    cfg = {"configurable": {"thread_id": "t-approve-2"}}

    graph.invoke(_initial_state(), cfg)
    final = graph.invoke(Command(resume="approve"), cfg)

    assert "__interrupt__" not in final
    assert final["gate1_decision"] == "approve"
    assert final["scene_plan"]["shots"][0]["shot_prompt"] == "p1"


def test_gate1_regenerate_loops_back_to_scenes() -> None:
    graph = build_graph(MemorySaver())
    cfg = {"configurable": {"thread_id": "t-regenerate"}}

    graph.invoke(_initial_state(), cfg)
    looped = graph.invoke(Command(resume="regenerate"), cfg)

    assert "__interrupt__" in looped

    final = graph.invoke(Command(resume="approve"), cfg)
    assert "__interrupt__" not in final
    assert final["gate1_decision"] == "approve"
