import argparse
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langchain_core.runnables import RunnableConfig  # noqa: E402
from langgraph.checkpoint.postgres import PostgresSaver  # noqa: E402
from langgraph.types import Command  # noqa: E402

from config.settings import settings  # noqa: E402
from src.pipeline.clients.llm import resolve_model  # noqa: E402
from src.pipeline.graph import build_graph  # noqa: E402
from src.store.repo import (  # noqa: E402
    SessionLocal,
    create_run,
    save_scene_plan,
    update_run_status,
)


def _checkpointer_conn_string() -> str:
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://")


def _print_plan(plan: dict) -> None:
    print("\nProposed shot list:")
    for shot in plan["shots"]:
        print(f"  [{shot['seq']}] {shot['shot_prompt']}")
        if shot["continuity_note"]:
            print(f"       continuity: {shot['continuity_note']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a story + scene breakdown for a brief.")
    parser.add_argument("brief")
    parser.add_argument(
        "--provider", default="anthropic", choices=["anthropic", "openai", "gemini"]
    )
    parser.add_argument("--model", default=None)
    parser.add_argument("--budget-cap-usd", type=float, default=0.0)
    args = parser.parse_args()

    model = resolve_model(args.provider, args.model)
    run_id = uuid.uuid4()
    graph_config: RunnableConfig = {"configurable": {"thread_id": str(run_id)}}

    with PostgresSaver.from_conn_string(_checkpointer_conn_string()) as checkpointer:
        checkpointer.setup()
        graph = build_graph(checkpointer)

        state = {
            "run_id": str(run_id),
            "brief": args.brief,
            "provider": args.provider,
            "model": model,
        }
        result = graph.invoke(state, graph_config)

        while "__interrupt__" in result:
            payload = result["__interrupt__"][0].value
            _print_plan(payload["scene_plan"])
            answer = input("\nApprove this plan? [y]es / [r]egenerate / [a]bort: ").strip().lower()
            if answer in ("y", "yes"):
                result = graph.invoke(Command(resume="approve"), graph_config)
            elif answer in ("r", "regenerate"):
                result = graph.invoke(Command(resume="regenerate"), graph_config)
            else:
                print("Aborted — nothing persisted.")
                return

    with SessionLocal() as session:
        create_run(session, run_id, args.brief, args.provider, model, args.budget_cap_usd)
        save_scene_plan(session, run_id, result["scene_plan"])
        update_run_status(session, run_id, "planned")

    print(f"\nRun {run_id} persisted with {len(result['scene_plan']['shots'])} shots.")


if __name__ == "__main__":
    main()
