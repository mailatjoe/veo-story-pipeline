import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _now() -> datetime:
    return datetime.now(UTC)


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[str] = mapped_column(String, default="single-user")
    brief: Mapped[str]
    status: Mapped[str] = mapped_column(default="pending")
    text_provider: Mapped[str]
    text_model: Mapped[str]
    budget_cap_usd: Mapped[float] = mapped_column(default=0.0)
    cost_total_usd: Mapped[float] = mapped_column(default=0.0)
    created_at: Mapped[datetime] = mapped_column(default=_now)


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[str] = mapped_column(String, default="single-user")
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("runs.id"))
    name: Mapped[str]
    canonical_description: Mapped[str] = mapped_column(default="")
    ref_uris: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(default=_now)


class Scene(Base):
    __tablename__ = "scenes"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[str] = mapped_column(String, default="single-user")
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("runs.id"))
    seq: Mapped[int]
    shot_prompt: Mapped[str]
    continuity_note: Mapped[str] = mapped_column(default="")
    keyframe_uri: Mapped[str | None] = mapped_column(default=None)
    status: Mapped[str] = mapped_column(default="planned")
    created_at: Mapped[datetime] = mapped_column(default=_now)
