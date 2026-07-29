import uuid
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from config.settings import settings
from src.store.models import Character, Run, Scene

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine)


def get_run(session: Session, run_id: uuid.UUID) -> Run | None:
    return session.get(Run, run_id)


def ensure_run(
    session: Session,
    run_id: uuid.UUID,
    brief: str,
    provider: str,
    model: str,
    budget_cap_usd: float = 0.0,
) -> Run:
    run = get_run(session, run_id)
    if run is not None:
        return run
    run = Run(
        id=run_id,
        brief=brief,
        text_provider=provider,
        text_model=model,
        budget_cap_usd=budget_cap_usd,
        status="pending",
    )
    session.add(run)
    session.commit()
    return run


def get_scenes(session: Session, run_id: uuid.UUID) -> list[Scene]:
    return (
        session.query(Scene)
        .filter(Scene.run_id == run_id)
        .order_by(Scene.seq)
        .all()
    )


def ensure_scenes(session: Session, run_id: uuid.UUID, plan: dict[str, Any]) -> list[Scene]:
    existing = get_scenes(session, run_id)
    if existing:
        return existing
    for shot in plan["shots"]:
        session.add(
            Scene(
                run_id=run_id,
                seq=shot["seq"],
                shot_prompt=shot["shot_prompt"],
                continuity_note=shot.get("continuity_note", ""),
            )
        )
    session.commit()
    return get_scenes(session, run_id)


def set_keyframe_uri(session: Session, scene_id: uuid.UUID, uri: str) -> None:
    session.query(Scene).filter(Scene.id == scene_id).update(
        {"keyframe_uri": uri, "status": "keyframed"}
    )
    session.commit()


def get_character(session: Session, run_id: uuid.UUID, name: str) -> Character | None:
    return (
        session.query(Character)
        .filter(Character.run_id == run_id, Character.name == name)
        .one_or_none()
    )


def save_character(
    session: Session,
    run_id: uuid.UUID,
    name: str,
    canonical_description: str,
    ref_uris: list[str],
) -> Character:
    character = Character(
        run_id=run_id,
        name=name,
        canonical_description=canonical_description,
        ref_uris=ref_uris,
    )
    session.add(character)
    session.commit()
    return character


def update_run_status(session: Session, run_id: uuid.UUID, status: str) -> None:
    session.query(Run).filter(Run.id == run_id).update({"status": status})
    session.commit()
