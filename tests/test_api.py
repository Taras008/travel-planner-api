import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main, services
from app.database import Base, get_db

AUTH = ("admin", "secret")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    database_url = f"sqlite:///{tmp_path / 'test.db'}"
    engine = create_engine(database_url, connect_args={"check_same_thread": False})
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    def fake_validate_place_exists(external_id: str):
        if external_id == "missing":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Place with external_id={external_id} was not found in Art Institute API",
            )
        return {"id": external_id, "title": f"Artwork {external_id}"}

    def fake_search_artworks(query: str, limit: int = 10):
        return [
            {
                "id": "129884",
                "title": f"{query.title()} Artwork",
                "artist_title": "Claude Monet",
                "image_id": "abc123",
            },
            {
                "id": "14572",
                "title": "Second Artwork",
                "artist_title": None,
                "image_id": None,
            },
        ][:limit]

    main.app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(services, "validate_place_exists", fake_validate_place_exists)
    monkeypatch.setattr(main, "search_artworks_sync", fake_search_artworks)

    with TestClient(main.app) as test_client:
        yield test_client

    main.app.dependency_overrides.clear()


def create_project(client: TestClient, *, name: str = "Chicago trip", places: list[dict] | None = None):
    payload = {
        "name": name,
        "description": "Museum itinerary",
        "start_date": "2026-07-01",
        "places": places if places is not None else [{"external_id": "129884", "notes": "Must see"}],
    }
    response = client.post("/projects", json=payload, auth=AUTH)
    assert response.status_code == status.HTTP_201_CREATED, response.text
    return response.json()


def test_endpoints_require_basic_auth(client):
    response = client.get("/projects")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.headers["www-authenticate"] == "Basic"


def test_endpoints_reject_invalid_basic_auth(client):
    response = client.get("/projects", auth=("admin", "wrong"))

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_search_external_places_returns_art_institute_results(client):
    response = client.get(
        "/external-places/search",
        params={"q": "monet", "limit": 1},
        auth=AUTH,
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == [
        {
            "external_id": "129884",
            "title": "Monet Artwork",
            "artist_title": "Claude Monet",
            "image_id": "abc123",
        }
    ]


def test_create_project_with_places_validates_and_stores_places(client):
    project = create_project(
        client,
        places=[
            {"external_id": "129884", "notes": "Must see"},
            {"external_id": "14572", "notes": "Second stop"},
        ],
    )

    assert project["name"] == "Chicago trip"
    assert project["description"] == "Museum itinerary"
    assert project["start_date"] == "2026-07-01"
    assert project["is_completed"] is False
    assert [place["external_id"] for place in project["places"]] == ["129884", "14572"]
    assert project["places"][0]["title"] == "Artwork 129884"


def test_create_project_rejects_invalid_request_body(client):
    response = client.post("/projects", json={"description": "Missing required name"}, auth=AUTH)

    assert response.status_code == 422


def test_create_project_requires_at_least_one_place(client):
    response = client.post("/projects", json={"name": "Empty trip", "places": []}, auth=AUTH)

    assert response.status_code == 422


def test_create_project_rejects_duplicate_places_in_same_request(client):
    response = client.post(
        "/projects",
        json={
            "name": "Duplicate places",
            "places": [
                {"external_id": "129884"},
                {"external_id": "129884"},
            ],
        },
        auth=AUTH,
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "duplicate" in response.json()["detail"].lower()


def test_create_project_rejects_more_than_ten_places(client):
    response = client.post(
        "/projects",
        json={
            "name": "Too many places",
            "places": [{"external_id": str(index)} for index in range(11)],
        },
        auth=AUTH,
    )

    assert response.status_code == 422


def test_create_project_rejects_place_missing_from_third_party_api(client):
    response = client.post(
        "/projects",
        json={
            "name": "Invalid place",
            "places": [{"external_id": "missing"}],
        },
        auth=AUTH,
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "not found" in response.json()["detail"]


def test_list_get_and_update_projects(client):
    project = create_project(client)

    list_response = client.get("/projects", auth=AUTH)
    assert list_response.status_code == status.HTTP_200_OK
    assert len(list_response.json()) == 1

    get_response = client.get(f"/projects/{project['id']}", auth=AUTH)
    assert get_response.status_code == status.HTTP_200_OK
    assert get_response.json()["id"] == project["id"]

    update_response = client.patch(
        f"/projects/{project['id']}",
        json={
            "name": "Updated trip",
            "description": "Updated description",
            "start_date": "2026-08-15",
        },
        auth=AUTH,
    )
    assert update_response.status_code == status.HTTP_200_OK
    assert update_response.json()["name"] == "Updated trip"
    assert update_response.json()["description"] == "Updated description"
    assert update_response.json()["start_date"] == "2026-08-15"


def test_list_projects_supports_completed_filter_and_pagination(client):
    first = create_project(client, name="First", places=[{"external_id": "1"}])
    create_project(client, name="Second", places=[{"external_id": "2"}])

    client.patch(
        f"/projects/{first['id']}/places/{first['places'][0]['id']}",
        json={"visited": True},
        auth=AUTH,
    )

    completed_response = client.get("/projects", params={"completed": True}, auth=AUTH)
    assert completed_response.status_code == status.HTTP_200_OK
    assert [project["name"] for project in completed_response.json()] == ["First"]

    paginated_response = client.get("/projects", params={"offset": 1, "limit": 1}, auth=AUTH)
    assert paginated_response.status_code == status.HTTP_200_OK
    assert len(paginated_response.json()) == 1
    assert paginated_response.json()[0]["name"] == "Second"


def test_delete_project_allows_unvisited_project(client):
    project = create_project(client)

    response = client.delete(f"/projects/{project['id']}", auth=AUTH)

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert client.get(f"/projects/{project['id']}", auth=AUTH).status_code == status.HTTP_404_NOT_FOUND


def test_delete_project_rejects_project_with_visited_place(client):
    project = create_project(client)
    place_id = project["places"][0]["id"]
    client.patch(f"/projects/{project['id']}/places/{place_id}", json={"visited": True}, auth=AUTH)

    response = client.delete(f"/projects/{project['id']}", auth=AUTH)

    assert response.status_code == status.HTTP_409_CONFLICT
    assert "cannot be deleted" in response.json()["detail"]


def test_add_place_validates_limit_and_prevents_duplicates(client):
    project = create_project(client, places=[{"external_id": "0"}])

    duplicate_response = client.post(
        f"/projects/{project['id']}/places",
        json={"external_id": "0"},
        auth=AUTH,
    )
    assert duplicate_response.status_code == status.HTTP_409_CONFLICT

    for index in range(1, 10):
        response = client.post(
            f"/projects/{project['id']}/places",
            json={"external_id": str(index)},
            auth=AUTH,
        )
        assert response.status_code == status.HTTP_201_CREATED

    over_limit_response = client.post(
        f"/projects/{project['id']}/places",
        json={"external_id": "10"},
        auth=AUTH,
    )
    assert over_limit_response.status_code == status.HTTP_400_BAD_REQUEST
    assert "at most 10 places" in over_limit_response.json()["detail"]


def test_add_place_rejects_place_missing_from_third_party_api(client):
    project = create_project(client)

    response = client.post(
        f"/projects/{project['id']}/places",
        json={"external_id": "missing"},
        auth=AUTH,
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "not found" in response.json()["detail"]


def test_list_get_and_update_places(client):
    project = create_project(client)
    place_id = project["places"][0]["id"]

    list_response = client.get(f"/projects/{project['id']}/places", auth=AUTH)
    assert list_response.status_code == status.HTTP_200_OK
    assert len(list_response.json()) == 1

    get_response = client.get(f"/projects/{project['id']}/places/{place_id}", auth=AUTH)
    assert get_response.status_code == status.HTTP_200_OK
    assert get_response.json()["external_id"] == "129884"

    update_response = client.patch(
        f"/projects/{project['id']}/places/{place_id}",
        json={"notes": "Visited today", "visited": True},
        auth=AUTH,
    )
    assert update_response.status_code == status.HTTP_200_OK
    assert update_response.json()["notes"] == "Visited today"
    assert update_response.json()["visited"] is True


def test_project_is_completed_only_when_all_places_are_visited(client):
    project = create_project(
        client,
        places=[
            {"external_id": "1"},
            {"external_id": "2"},
        ],
    )
    first_place_id = project["places"][0]["id"]
    second_place_id = project["places"][1]["id"]

    client.patch(
        f"/projects/{project['id']}/places/{first_place_id}",
        json={"visited": True},
        auth=AUTH,
    )
    partially_visited_project = client.get(f"/projects/{project['id']}", auth=AUTH).json()
    assert partially_visited_project["is_completed"] is False

    client.patch(
        f"/projects/{project['id']}/places/{second_place_id}",
        json={"visited": True},
        auth=AUTH,
    )
    completed_project = client.get(f"/projects/{project['id']}", auth=AUTH).json()
    assert completed_project["is_completed"] is True

    client.patch(
        f"/projects/{project['id']}/places/{second_place_id}",
        json={"visited": False},
        auth=AUTH,
    )
    reopened_project = client.get(f"/projects/{project['id']}", auth=AUTH).json()
    assert reopened_project["is_completed"] is False


def test_adding_unvisited_place_to_completed_project_marks_project_incomplete(client):
    project = create_project(client)
    first_place_id = project["places"][0]["id"]

    client.patch(f"/projects/{project['id']}/places/{first_place_id}", json={"visited": True}, auth=AUTH)
    assert client.get(f"/projects/{project['id']}", auth=AUTH).json()["is_completed"] is True

    response = client.post(f"/projects/{project['id']}/places", json={"external_id": "2"}, auth=AUTH)

    assert response.status_code == status.HTTP_201_CREATED
    assert client.get(f"/projects/{project['id']}", auth=AUTH).json()["is_completed"] is False


def test_missing_project_and_place_return_404(client):
    assert client.get("/projects/999", auth=AUTH).status_code == status.HTTP_404_NOT_FOUND
    assert client.post("/projects/999/places", json={"external_id": "1"}, auth=AUTH).status_code == 404

    project = create_project(client)
    response = client.get(f"/projects/{project['id']}/places/999", auth=AUTH)
    assert response.status_code == status.HTTP_404_NOT_FOUND
