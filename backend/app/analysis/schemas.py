from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    page: int = Field(ge=1)
    quote: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=600)]


Missing = Literal["未提及"]
Dimension = Annotated[list[Evidence], Field(min_length=1, max_length=6)] | Missing
MISSING: Missing = "未提及"


class AnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    background: Dimension
    research_question: Dimension
    core_method: Dimension
    network_architecture: Dimension
    innovations: Dimension
    experimental_design: Dimension
    experimental_results: Dimension
    limitations: Dimension


DIMENSIONS = tuple(AnalysisResult.model_fields)


class AnalysisRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: Literal["running", "ready", "failed"]
    provider: str
    model: str | None
    created_at: datetime
    finished_at: datetime | None
    error_code: str | None


class AnalysisDetail(AnalysisRecord):
    result: AnalysisResult | None
