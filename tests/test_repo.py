import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.store import repo
from src.store.models import Base, Run, Scene


def _session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


_PLAN = {
    "shots": [
        {"seq": 1, "shot_prompt": "p1", "continuity_note": ""},
        {"seq": 2, "shot_prompt": "p2", "continuity_note": "c2"},
    ]
}


def test_ensure_run_and_ensure_scenes_round_trip() -> None:
    session = _session()
    run_id = uuid.uuid4()

    repo.ensure_run(session, run_id, "a brief", "anthropic", "claude-sonnet-5")
    repo.ensure_scenes(session, run_id, _PLAN)
    repo.update_run_status(session, run_id, "planned")

    run = session.get(Run, run_id)
    assert run is not None
    assert run.status == "planned"
    assert run.text_provider == "anthropic"

    scenes = session.query(Scene).filter(Scene.run_id == run_id).order_by(Scene.seq).all()
    assert [s.shot_prompt for s in scenes] == ["p1", "p2"]
    assert scenes[1].continuity_note == "c2"


def test_ensure_run_and_ensure_scenes_are_idempotent() -> None:
    session = _session()
    run_id = uuid.uuid4()

    repo.ensure_run(session, run_id, "a brief", "openai", "gpt-5-nano")
    repo.ensure_run(session, run_id, "a different brief", "anthropic", "claude-sonnet-5")
    repo.ensure_scenes(session, run_id, _PLAN)
    repo.ensure_scenes(session, run_id, _PLAN)

    run = session.get(Run, run_id)
    assert run is not None
    assert run.brief == "a brief"  # first write wins, second call is a no-op

    scenes = session.query(Scene).filter(Scene.run_id == run_id).all()
    assert len(scenes) == 2  # not duplicated


def test_character_round_trip_and_idempotency_lookup() -> None:
    session = _session()
    run_id = uuid.uuid4()
    repo.ensure_run(session, run_id, "a brief", "openai", "gpt-5-nano")

    assert repo.get_character(session, run_id, "Kai") is None

    repo.save_character(session, run_id, "Kai", "a lighthouse keeper", ["uri1", "uri2"])

    character = repo.get_character(session, run_id, "Kai")
    assert character is not None
    assert character.canonical_description == "a lighthouse keeper"
    assert character.ref_uris == ["uri1", "uri2"]


def test_set_keyframe_uri() -> None:
    session = _session()
    run_id = uuid.uuid4()
    repo.ensure_run(session, run_id, "a brief", "openai", "gpt-5-nano")
    scenes = repo.ensure_scenes(session, run_id, _PLAN)

    repo.set_keyframe_uri(session, scenes[0].id, "keyframes/1.png")

    refreshed = repo.get_scenes(session, run_id)
    assert refreshed[0].keyframe_uri == "keyframes/1.png"
    assert refreshed[0].status == "keyframed"
    assert refreshed[1].keyframe_uri is None
