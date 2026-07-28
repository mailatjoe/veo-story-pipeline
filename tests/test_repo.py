import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.store import repo
from src.store.models import Base, Run, Scene


def _session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_create_run_and_save_scene_plan_round_trip() -> None:
    session = _session()
    run_id = uuid.uuid4()

    repo.create_run(session, run_id, "a brief", "anthropic", "claude-sonnet-5")
    plan = {
        "shots": [
            {"seq": 1, "shot_prompt": "p1", "continuity_note": ""},
            {"seq": 2, "shot_prompt": "p2", "continuity_note": "c2"},
        ]
    }
    repo.save_scene_plan(session, run_id, plan)
    repo.update_run_status(session, run_id, "planned")

    run = session.get(Run, run_id)
    assert run is not None
    assert run.status == "planned"
    assert run.text_provider == "anthropic"

    scenes = session.query(Scene).filter(Scene.run_id == run_id).order_by(Scene.seq).all()
    assert [s.shot_prompt for s in scenes] == ["p1", "p2"]
    assert scenes[1].continuity_note == "c2"
