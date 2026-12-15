import re
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.auth.security import MAX_SQLITE_ID

ResourceId = Annotated[int, Field(ge=1, le=MAX_SQLITE_ID)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
ShortName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s<>]+", re.ASCII | re.IGNORECASE)


class PaperMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    authors: str | None = Field(default=None, max_length=2048)
    abstract: str | None = Field(default=None, max_length=12000)
    doi: str | None = Field(default=None, max_length=255)
    publication_year: int | None = Field(default=None, ge=1000, le=9999)

    @field_validator("doi")
    @classmethod
    def normalize_doi(cls, doi: str | None) -> str | None:
        if not doi:
            return None
        value = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", doi.casefold())
        if not DOI_RE.fullmatch(value):
            raise ValueError("Invalid DOI.")
        return value


class PaperCreate(PaperMetadata):
    title: Title
    folder_id: ResourceId | None = None
    tag_ids: list[ResourceId] = Field(default_factory=list, max_length=50)


class PaperPatch(PaperMetadata):
    title: Title | None = None
    folder_id: ResourceId | None = None
    tag_ids: list[ResourceId] = Field(default_factory=list, max_length=50)

    @field_validator("title")
    @classmethod
    def supplied_title_cannot_be_null(cls, title: str | None) -> str:
        if title is None:
            raise ValueError("Title is required.")
        return title


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    page_count: int | None
    last_page: int
    parse_status: str
    parse_error: str | None


class NameChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ShortName


class NamedItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class PaperResponse(BaseModel):
    id: int
    title: str
    authors: str | None
    abstract: str | None
    doi: str | None
    publication_year: int | None
    folder_id: int | None
    tags: list[NamedItem]
    document: DocumentResponse | None


class PaperPage(BaseModel):
    items: list[PaperResponse]
    total: int
    page: int
    page_size: int


class ReadingProgress(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: ResourceId
