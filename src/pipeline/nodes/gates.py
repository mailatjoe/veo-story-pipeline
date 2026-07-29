from langgraph.types import interrupt

from src.pipeline.state import PipelineState


def gate1_node(state: PipelineState) -> dict[str, str]:
    decision = interrupt({"scene_plan": state["scene_plan"]})
    return {"gate1_decision": decision}


def gate2_node(state: PipelineState) -> dict[str, str]:
    decision = interrupt(
        {"characters": state["characters"], "scene_plan": state["scene_plan"]}
    )
    return {"gate2_decision": decision}
