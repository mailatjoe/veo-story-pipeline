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
from src.store import repo  # noqa: E402


def _checkpointer_conn_string() -> str:
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://")


def _print_scene_plan(plan: dict) -> None:
    print("\nShot list:")
    for shot in plan["shots"]:
        print(f"  [{shot['seq']}] {shot['shot_prompt']}")
        if shot.get("continuity_note"):
            print(f"       continuity: {shot['continuity_note']}")
        if shot.get("keyframe_uri"):
            print(f"       keyframe: {shot['keyframe_uri']}")


def _print_gate1(payload: dict) -> None:
    _print_scene_plan(payload["scene_plan"])


def _print_gate2(payload: dict) -> None:
    print("\nCharacters:")
    for character in payload["characters"]:
        print(f"  {character['name']}: {len(character['ref_uris'])} reference image(s)")
        for uri in character["ref_uris"]:
            print(f"       {uri}")
    _print_scene_plan(payload["scene_plan"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the story -> keyframes pipeline for a brief.")
    parser.add_argument("brief", nargs="?", default=None)
    parser.add_argument(
        "--provider", default="openai", choices=["openai", "gemini", "anthropic"]
    )
    parser.add_argument("--model", default=None)
    parser.add_argument("--budget-cap-usd", type=float, default=0.0)
    parser.add_argument(
        "--resume",
        default=None,
        metavar="RUN_ID",
        help="Resume an existing run (only runs that already cleared Gate 1 can be resumed).",
    )
    args = parser.parse_args()

    if args.resume:
        run_uuid = uuid.UUID(args.resume)
        with repo.SessionLocal() as session:
            run = repo.get_run(session, run_uuid)
        if run is None:
            raise SystemExit(
                f"no run found with id {run_uuid} "
                "(only runs that already cleared Gate 1 can be resumed)"
            )
        run_id = run_uuid
        graph_input = None
    else:
        if not args.brief:
            raise SystemExit("brief is required unless --resume is given")
        model = resolve_model(args.provider, args.model)
        run_id = uuid.uuid4()
        graph_input = {
            "run_id": str(run_id),
            "brief": args.brief,
            "provider": args.provider,
            "model": model,
        }

    graph_config: RunnableConfig = {"configurable": {"thread_id": str(run_id)}}

    with PostgresSaver.from_conn_string(_checkpointer_conn_string()) as checkpointer:
        checkpointer.setup()
        graph = build_graph(checkpointer)

        result = graph.invoke(graph_input, graph_config)

        while "__interrupt__" in result:
            interrupt_ = result["__interrupt__"][0]
            payload = interrupt_.value

            if "characters" in payload:
                _print_gate2(payload)
            else:
                _print_gate1(payload)

            answer = input("\nApprove? [y]es / [r]egenerate / [a]bort: ").strip().lower()
            if answer in ("y", "yes"):
                result = graph.invoke(Command(resume="approve"), graph_config)
            elif answer in ("r", "regenerate"):
                result = graph.invoke(Command(resume="regenerate"), graph_config)
            else:
                print(f"Paused — resume later with: --resume {run_id}")
                return

    if "scene_plan" not in result:
        print(f"\nRun {run_id} did not complete.")
        return

    print(f"\nRun {run_id} complete with {len(result['scene_plan']['shots'])} keyframed shots.")


if __name__ == "__main__":
    main()
