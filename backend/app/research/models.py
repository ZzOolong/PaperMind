from datetime import datetime

from sqlalchemy import JSON, ForeignKey, ForeignKeyConstraint, Index, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models import TimestampMixin


class Comparison(Base):
    __tablename__ = "comparisons"
    __table_args__ = (
        Index("ix_comparisons_user_id_id", "user_id", "id"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    provider: Mapped[str]
    model: Mapped[str | None]
    result: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(server_default=func.current_timestamp())


class ReadingNote(TimestampMixin, Base):
    __tablename__ = "reading_notes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "paper_id"], ["papers.user_id", "papers.id"], ondelete="CASCADE"
        ),
        UniqueConstraint("user_id", "id", name="uq_reading_notes_user_id_id"),
        Index("ix_reading_notes_user_id_paper_id", "user_id", "paper_id"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    paper_id: Mapped[int]
    page_number: Mapped[int | None]
    title: Mapped[str]
    content: Mapped[str] = mapped_column(Text)
    favorite: Mapped[bool]


class ReadingNoteTag(Base):
    __tablename__ = "reading_note_tags"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "note_id"],
            ["reading_notes.user_id", "reading_notes.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["user_id", "tag_id"], ["tags.user_id", "tags.id"], ondelete="CASCADE"
        ),
        Index("ix_reading_note_tags_user_id_tag_id", "user_id", "tag_id"),
    )

    user_id: Mapped[int] = mapped_column(primary_key=True)
    note_id: Mapped[int] = mapped_column(primary_key=True)
    tag_id: Mapped[int] = mapped_column(primary_key=True)
