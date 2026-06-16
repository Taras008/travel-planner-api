from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class PlaceImport(BaseModel):
    external_id: str = Field(..., min_length=1, max_length=80)
    notes: str | None = None


class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str | None = None
    start_date: date | None = None


class ProjectCreate(ProjectBase):
    places: list[PlaceImport] = Field(..., min_length=1, max_length=10)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    start_date: date | None = None


class PlaceCreate(PlaceImport):
    pass


class PlaceUpdate(BaseModel):
    notes: str | None = None
    visited: bool | None = None


class PlaceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    external_id: str
    title: str
    notes: str | None
    visited: bool
    created_at: datetime
    updated_at: datetime


class ExternalPlaceRead(BaseModel):
    external_id: str
    title: str
    artist_title: str | None = None
    image_id: str | None = None


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    start_date: date | None
    is_completed: bool
    created_at: datetime
    updated_at: datetime
    places: list[PlaceRead] = []


class ProjectListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    start_date: date | None
    is_completed: bool
    created_at: datetime
    updated_at: datetime
