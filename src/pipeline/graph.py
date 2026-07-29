from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from src.pipeline.nodes.characters import characters_node
from src.pipeline.nodes.gates import gate1_node, gate2_node
from src.pipeline.nodes.keyframes import keyframes_node
from src.pipeline.nodes.persist import persist_plan_node
from src.pipeline.nodes.scenes import scenes_node
from src.pipeline.nodes.story import story_node
from src.pipeline.state import PipelineState


def _route_gate1(state: PipelineState) -> str:
    return "scenes" if state.get("gate1_decision") == "regenerate" else "persist_plan"


def _route_gate2(state: PipelineState) -> str:
    return "keyframes" if state.get("gate2_decision") == "regenerate" else END


def build_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    graph = StateGraph(PipelineState)
    graph.add_node("story", story_node)
    graph.add_node("scenes", scenes_node)
    graph.add_node("gate1", gate1_node)
    graph.add_node("persist_plan", persist_plan_node)
    graph.add_node("characters", characters_node)
    graph.add_node("keyframes", keyframes_node)
    graph.add_node("gate2", gate2_node)

    graph.add_edge(START, "story")
    graph.add_edge("story", "scenes")
    graph.add_edge("scenes", "gate1")
    graph.add_conditional_edges(
        "gate1", _route_gate1, {"scenes": "scenes", "persist_plan": "persist_plan"}
    )
    graph.add_edge("persist_plan", "characters")
    graph.add_edge("characters", "keyframes")
    graph.add_edge("keyframes", "gate2")
    graph.add_conditional_edges("gate2", _route_gate2, {"keyframes": "keyframes", END: END})

    return graph.compile(checkpointer=checkpointer)
