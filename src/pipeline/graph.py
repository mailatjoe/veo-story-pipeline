from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from src.pipeline.nodes.gates import gate1_node
from src.pipeline.nodes.scenes import scenes_node
from src.pipeline.nodes.story import story_node
from src.pipeline.state import PipelineState


def _route_gate1(state: PipelineState) -> str:
    return "scenes" if state.get("gate1_decision") == "regenerate" else END


def build_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    graph = StateGraph(PipelineState)
    graph.add_node("story", story_node)
    graph.add_node("scenes", scenes_node)
    graph.add_node("gate1", gate1_node)

    graph.add_edge(START, "story")
    graph.add_edge("story", "scenes")
    graph.add_edge("scenes", "gate1")
    graph.add_conditional_edges("gate1", _route_gate1, {"scenes": "scenes", END: END})

    return graph.compile(checkpointer=checkpointer)
