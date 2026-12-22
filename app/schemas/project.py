from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.schemas.project_status import ProjectStatusLiteral


class ProjectBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    description: str = Field(..., min_length=1, max_length=20000)
    tech_stack: str | None = Field(None, max_length=2000)
    live_url: HttpUrl | None = None
    repo_url: HttpUrl | None = None
    image_url: HttpUrl | None = None
    status: ProjectStatusLiteral = "live"
    is_featured: bool = False
    sort_order: int = Field(100, ge=0, le=9999)


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    """PATCH-like: solo campos enviados se actualizan."""

    title: str | None = Field(None, min_length=1, max_length=500)
    description: str | None = Field(None, min_length=1, max_length=20000)
    tech_stack: str | None = Field(None, max_length=2000)
    live_url: HttpUrl | None = None
    repo_url: HttpUrl | None = None
    image_url: HttpUrl | None = None
    status: ProjectStatusLiteral | None = None
    is_featured: bool | None = None
    sort_order: int | None = Field(None, ge=0, le=9999)


class ProjectResponse(ProjectBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime | None = None
    visits: int = 0
