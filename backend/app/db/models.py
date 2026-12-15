from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.current_timestamp(), onupdate=func.current_timestamp()
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    papers: Mapped[list["Paper"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )


class Paper(TimestampMixin, Base):
    __tablename__ = "papers"
    __table_args__ = (
        UniqueConstraint("user_id", "id", name="uq_papers_user_id_id"),
        UniqueConstraint("user_id", "doi", name="uq_papers_user_id_doi"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(512))
    authors: Mapped[str | None] = mapped_column(String(2048))
    abstract: Mapped[str | None] = mapped_column(Text)
    doi: Mapped[str | None] = mapped_column(String(255))
    publication_year: Mapped[int | None]
    user: Mapped[User] = relationship(back_populates="papers")
    documents: Mapped[list["Document"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan", passive_deletes=True
    )


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "paper_id"], ["papers.user_id", "papers.id"], ondelete="CASCADE"
        ),
        UniqueConstraint("user_id", "id", name="uq_documents_user_id_id"),
        UniqueConstraint("user_id", "sha256", name="uq_documents_user_id_sha256"),
        Index("ix_documents_user_id_paper_id", "user_id", "paper_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    paper_id: Mapped[int]
    storage_key: Mapped[str] = mapped_column(String(255), unique=True)
    sha256: Mapped[str] = mapped_column(String(64))
    parse_status: Mapped[str] = mapped_column(String(32), server_default="pending")
    parse_error: Mapped[str | None] = mapped_column(String(64))
    page_count: Mapped[int | None]
    last_page: Mapped[int] = mapped_column(server_default="1")
    paper: Mapped[Paper] = relationship(back_populates="documents")
    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", passive_deletes=True
    )
    index_jobs: Mapped[list["IndexJob"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", passive_deletes=True
    )


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "document_id"], ["documents.user_id", "documents.id"], ondelete="CASCADE"
        ),
        UniqueConstraint(
            "user_id",
            "document_id",
            "parser_version",
            "ordinal",
            name="uq_chunks_document_version_ordinal",
        ),
        CheckConstraint("page_number >= 1", name="positive_page_number"),
        CheckConstraint("ordinal >= 0", name="nonnegative_ordinal"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    document_id: Mapped[int]
    page_number: Mapped[int]
    ordinal: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    parser_version: Mapped[str] = mapped_column(String(64))
    document: Mapped[Document] = relationship(back_populates="chunks")


class IndexJob(TimestampMixin, Base):
    __tablename__ = "index_jobs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "document_id"], ["documents.user_id", "documents.id"], ondelete="CASCADE"
        ),
        UniqueConstraint(
            "user_id", "document_id", "index_version", name="uq_index_jobs_document_version"
        ),
        CheckConstraint("attempts >= 0", name="nonnegative_attempts"),
        Index("ix_index_jobs_user_id_status_updated_at", "user_id", "status", "updated_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    document_id: Mapped[int]
    index_version: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), server_default="pending")
    attempts: Mapped[int] = mapped_column(server_default="0")
    last_error_code: Mapped[str | None] = mapped_column(String(64))
    document: Mapped[Document] = relationship(back_populates="index_jobs")
