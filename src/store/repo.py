import uuid
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from config.settings import settings
from src.store.models import Run, Scene

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine)


def create_run(
    session: Session,
    run_id: uuid.UUID,
    brief: str,
    provider: str,
    model: str,
    budget_cap_usd: float = 0.0,
) -> Run:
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


def save_scene_plan(session: Session, run_id: uuid.UUID, plan: dict[str, Any]) -> None:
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


def update_run_status(session: Session, run_id: uuid.UUID, status: str) -> None:
    session.query(Run).filter(Run.id == run_id).update({"status": status})
    session.commit()
