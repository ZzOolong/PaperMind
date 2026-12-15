from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LibraryName:
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(80, collation="NOCASE"))


class Folder(LibraryName, Base):
    __tablename__ = "folders"
    __table_args__ = (
        UniqueConstraint("user_id", "id", name="uq_folders_user_id_id"),
        UniqueConstraint("user_id", "name", name="uq_folders_user_id_name"),
    )


class Tag(LibraryName, Base):
    __tablename__ = "tags"
    __table_args__ = (
        UniqueConstraint("user_id", "id", name="uq_tags_user_id_id"),
        UniqueConstraint("user_id", "name", name="uq_tags_user_id_name"),
    )


class PaperFolder(Base):
    __tablename__ = "paper_folders"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "paper_id"], ["papers.user_id", "papers.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["user_id", "folder_id"], ["folders.user_id", "folders.id"], ondelete="CASCADE"
        ),
        Index("ix_paper_folders_user_id_folder_id", "user_id", "folder_id"),
    )

    user_id: Mapped[int] = mapped_column(primary_key=True)
    paper_id: Mapped[int] = mapped_column(primary_key=True)
    folder_id: Mapped[int]


class PaperTag(Base):
    __tablename__ = "paper_tags"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "paper_id"], ["papers.user_id", "papers.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["user_id", "tag_id"], ["tags.user_id", "tags.id"], ondelete="CASCADE"
        ),
        Index("ix_paper_tags_user_id_tag_id", "user_id", "tag_id"),
    )

    user_id: Mapped[int] = mapped_column(primary_key=True)
    paper_id: Mapped[int] = mapped_column(primary_key=True)
    tag_id: Mapped[int] = mapped_column(primary_key=True)
