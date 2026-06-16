from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.art_api import search_artworks_sync, validate_place_exists
from app.auth import require_basic_auth
from app.database import Base, engine, get_db
from app.models import ProjectPlace, TravelProject
from app.schemas import (
    PlaceCreate,
    ExternalPlaceRead,
    PlaceRead,
    PlaceUpdate,
    ProjectCreate,
    ProjectListItem,
    ProjectRead,
    ProjectUpdate,
)

MAX_PLACES_PER_PROJECT = 10


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Travel Planner API", version="0.1.0", lifespan=lifespan)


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


@app.get("/external-places/search", response_model=list[ExternalPlaceRead])
def search_external_places(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=10, ge=1, le=25),
    _: str = Depends(require_basic_auth),
) -> list[ExternalPlaceRead]:
    artworks = search_artworks_sync(q, limit)
    return [
        ExternalPlaceRead(
            external_id=str(artwork["id"]),
            title=artwork.get("title") or f"Artwork {artwork['id']}",
            artist_title=artwork.get("artist_title"),
            image_id=artwork.get("image_id"),
        )
        for artwork in artworks
        if artwork.get("id") is not None
    ]


@app.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    _: str = Depends(require_basic_auth),
    db: Session = Depends(get_db),
) -> TravelProject:
    external_ids = [place.external_id for place in payload.places]
    if len(external_ids) != len(set(external_ids)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A project cannot contain duplicate external places",
        )

    project = TravelProject(
        name=payload.name,
        description=payload.description,
        start_date=payload.start_date,
    )
    db.add(project)
    db.flush()

    for place in payload.places:
        db.add(build_project_place(project.id, place.external_id, place.notes))

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project contains duplicate places",
        ) from exc

    return get_project_or_404(db, project.id)


@app.get("/projects", response_model=list[ProjectListItem])
def list_projects(
    _: str = Depends(require_basic_auth),
    db: Session = Depends(get_db),
    completed: bool | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[TravelProject]:
    statement = select(TravelProject).order_by(TravelProject.id).offset(offset).limit(limit)
    if completed is not None:
        statement = statement.where(TravelProject.is_completed == completed)
    return list(db.scalars(statement))


@app.get("/projects/{project_id}", response_model=ProjectRead)
def get_project(
    project_id: int,
    _: str = Depends(require_basic_auth),
    db: Session = Depends(get_db),
) -> TravelProject:
    return get_project_or_404(db, project_id)


@app.patch("/projects/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    _: str = Depends(require_basic_auth),
    db: Session = Depends(get_db),
) -> TravelProject:
    project = get_project_or_404(db, project_id)
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(project, field, value)
    db.commit()
    return get_project_or_404(db, project.id)


@app.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    _: str = Depends(require_basic_auth),
    db: Session = Depends(get_db),
) -> Response:
    project = get_project_or_404(db, project_id)
    if any(place.visited for place in project.places):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project cannot be deleted because at least one place is visited",
        )
    db.delete(project)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/projects/{project_id}/places",
    response_model=PlaceRead,
    status_code=status.HTTP_201_CREATED,
)
def add_place(
    project_id: int,
    payload: PlaceCreate,
    _: str = Depends(require_basic_auth),
    db: Session = Depends(get_db),
) -> ProjectPlace:
    project = get_project_or_404(db, project_id)
    if len(project.places) >= MAX_PLACES_PER_PROJECT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A project can contain at most 10 places",
        )
    if any(place.external_id == payload.external_id for place in project.places):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This external place is already added to the project",
        )

    place = build_project_place(project.id, payload.external_id, payload.notes)
    db.add(place)
    project.places.append(place)
    ensure_project_completion(project)
    db.commit()
    db.refresh(place)
    return place


@app.get("/projects/{project_id}/places", response_model=list[PlaceRead])
def list_places(
    project_id: int,
    _: str = Depends(require_basic_auth),
    db: Session = Depends(get_db),
) -> list[ProjectPlace]:
    project = get_project_or_404(db, project_id)
    return project.places


@app.get("/projects/{project_id}/places/{place_id}", response_model=PlaceRead)
def get_place(
    project_id: int,
    place_id: int,
    _: str = Depends(require_basic_auth),
    db: Session = Depends(get_db),
) -> ProjectPlace:
    return get_place_or_404(db, project_id, place_id)


@app.patch("/projects/{project_id}/places/{place_id}", response_model=PlaceRead)
def update_place(
    project_id: int,
    place_id: int,
    payload: PlaceUpdate,
    _: str = Depends(require_basic_auth),
    db: Session = Depends(get_db),
) -> ProjectPlace:
    project = get_project_or_404(db, project_id)
    place = get_place_or_404(db, project_id, place_id)
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(place, field, value)
    ensure_project_completion(project)
    db.commit()
    db.refresh(place)
    return place
