from config.settings import settings
from src.pipeline import prompts
from src.pipeline.clients.llm import build_client
from src.pipeline.state import PipelineState


def story_node(state: PipelineState) -> dict[str, str]:
    client = build_client(
        state["provider"],
        state["model"],
        anthropic_api_key=settings.anthropic_api_key,
        openai_api_key=settings.openai_api_key,
        gemini_api_key=settings.gemini_api_key,
    )
    system = prompts.load("story_system.md")
    story = client.generate(system, state["brief"])
    return {"story": story}
