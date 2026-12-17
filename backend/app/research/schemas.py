from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.library.schemas import NamedItem, ResourceId

DIMENSIONS = {
    "research_question": "研究问题",
    "core_method": "核心方法",
    "network_architecture": "网络架构",
    "innovations": "创新点",
    "training_method": "训练方法",
    "datasets": "数据集",
    "metrics": "评价指标",
    "limitations": "局限性",
}
Dimension = Literal[
    "research_question",
    "core_method",
    "network_architecture",
    "innovations",
    "training_method",
    "datasets",
    "metrics",
    "limitations",
]


class PaperSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paper_ids: list[ResourceId] = Field(min_length=1, max_length=50)

    @field_validator("paper_ids")
    @classmethod
    def unique_ids(cls, ids: list[int]) -> list[int]:
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate paper IDs.")
        return ids


class ComparisonRequest(PaperSelection):
    paper_ids: list[ResourceId] = Field(min_length=2, max_length=5)


class ComparedPaper(BaseModel):
    id: int
    title: str
    analysis_id: int


class Fact(BaseModel):
    id: str
    paper_id: int
    dimension: Dimension
    page: int
    quote: str


class ComparisonObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    dimension: Dimension
    relation: Literal["shared_focus", "different_focus"]
    fact_ids: list[str] = Field(min_length=2, max_length=5)


class ComparisonJudgment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    observations: list[ComparisonObservation] = Field(max_length=8)


class ComparisonResult(ComparisonJudgment):
    facts: list[Fact]
    papers: list[ComparedPaper]


class ComparisonRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    provider: str
    model: str | None
    created_at: datetime
    result: ComparisonResult


class ComparisonHistoryItem(BaseModel):
    id: int
    created_at: datetime
    titles: list[str]


class NoteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30000)
    ]
    page_number: ResourceId | None = None
    favorite: bool = False
    tag_ids: list[ResourceId] = Field(default_factory=list, max_length=30)


class NoteCreate(NoteInput):
    paper_id: ResourceId


class NoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    paper_id: int
    paper_title: str
    title: str
    content: str
    page_number: int | None
    favorite: bool
    tags: list[NamedItem]
    created_at: datetime
    updated_at: datetime
