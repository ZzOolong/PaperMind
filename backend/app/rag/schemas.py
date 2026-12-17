from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.library.schemas import ResourceId

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=2000)]


class SessionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paper_ids: list[ResourceId] = Field(min_length=1, max_length=10)


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Question


class PaperScope(BaseModel):
    paper_id: int
    document_id: int
    title: str
    available: bool


class Citation(BaseModel):
    source_id: str
    paper_id: int
    document_id: int
    title: str
    page_number: int
    chunk_id: str
    start: int
    end: int
    quote: str
    available: bool = True


class Answer(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    number: int
    question: str
    answer: str
    citations: list[Citation]
    sufficient: bool
    provider: str


class SessionSummary(BaseModel):
    id: int
    title: str
    created_at: datetime
    papers: list[PaperScope]


class SessionDetail(SessionSummary):
    turns: list[Answer]


class QuoteSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source_id: Annotated[str, StringConstraints(pattern=r"^S[1-9][0-9]*$")]
    quote: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=700)]


class ModelAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    status: Literal["answered", "insufficient"]
    evidence: list[QuoteSelection] = Field(max_length=6)
