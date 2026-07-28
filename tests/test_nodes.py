import pytest

from src.pipeline.nodes.scenes import scenes_node
from src.pipeline.nodes.story import story_node
from src.pipeline.state import PipelineState

FENCED_PLAN = """```json
{
  "shots": [
    {"seq": 1, "shot_prompt": "Wide shot of a lighthouse at dawn.", "continuity_note": ""},
    {
      "seq": 2,
      "shot_prompt": "Keeper opens a bottle on the rocks.",
      "continuity_note": "Same lighting and wardrobe."
    }
  ]
}
```"""


class _FakeClient:
    def __init__(self, response: str) -> None:
        self._response = response

    def generate(self, system: str, user: str) -> str:
        return self._response


def _state(**overrides: object) -> PipelineState:
    base: PipelineState = {
        "run_id": "r1",
        "brief": "a lighthouse keeper finds a message in a bottle",
        "provider": "anthropic",
        "model": "claude-sonnet-5",
    }
    base.update(overrides)  # type: ignore[typeddict-item]
    return base


def test_story_node_returns_generated_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "src.pipeline.nodes.story.build_client",
        lambda *a, **k: _FakeClient("A lighthouse keeper finds a message in a bottle."),
    )
    result = story_node(_state())
    assert result["story"] == "A lighthouse keeper finds a message in a bottle."


def test_scenes_node_parses_fenced_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "src.pipeline.nodes.scenes.build_client", lambda *a, **k: _FakeClient(FENCED_PLAN)
    )
    result = scenes_node(_state(story="A lighthouse keeper finds a message in a bottle."))
    shots = result["scene_plan"]["shots"]
    assert [s["seq"] for s in shots] == [1, 2]
    assert shots[0]["shot_prompt"] == "Wide shot of a lighthouse at dawn."
    assert shots[1]["continuity_note"] == "Same lighting and wardrobe."
