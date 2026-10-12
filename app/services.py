from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.art_api import validate_place_exists
from app.models import ProjectPlace, TravelProject

MAX_PLACES_PER_PROJECT = 10


def get_project_or_404(db: Session, project_id: int) -> TravelProject:
    project = db.scalar(
        select(TravelProject)
        .where(TravelProject.id == project_id)
        .options(selectinload(TravelProject.places))
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def get_place_or_404(db: Session, project_id: int, place_id: int) -> ProjectPlace:
    place = db.scalar(
        select(ProjectPlace).where(
            ProjectPlace.project_id == project_id,
            ProjectPlace.id == place_id,
        )
    )
    if place is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Place not found")
    return place


def ensure_project_completion(project: TravelProject) -> None:
    project.is_completed = bool(project.places) and all(place.visited for place in project.places)


def build_project_place(project_id: int, external_id: str, notes: str | None) -> ProjectPlace:
    artwork = validate_place_exists(external_id)
    title = artwork.get("title") or f"Artwork {external_id}"
    return ProjectPlace(project_id=project_id, external_id=external_id, title=title, notes=notes)
