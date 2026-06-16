# Travel Planner API

FastAPI CRUD application for managing travel projects, places imported from the Art Institute of Chicago API, and notes attached to those places.

## Features

- Create, list, update, get, and delete travel projects.
- Create a project with imported places in one request.
- Search places from the Art Institute of Chicago API before adding them to projects.
- Validate every external place against the Art Institute of Chicago API before storing it.
- Add, list, get, and update places inside a project.
- Store notes and mark places as visited.
- Automatically mark a project as completed when all its places are visited.
- Prevent deleting projects that already contain visited places.
- Enforce maximum 10 places per project.
- Prevent duplicate external places in the same project.
- Basic pagination and completed filtering for projects.
- Cached third-party API lookups.
- Basic authentication for all API endpoints.

## Run Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m ensurepip --upgrade
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Default Basic Auth credentials:

- Username: `admin`
- Password: `secret`

The API will be available at:

- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI JSON: http://127.0.0.1:8000/openapi.json
- Postman collection: `postman/Travel_Planner_API.postman_collection.json`

## Run With Docker

```bash
docker compose up --build
```

## Run Tests

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
```

## Environment Variables

- `DATABASE_URL`: SQLAlchemy database URL. Default: `sqlite:///./travel_planner.db`
- `ART_API_BASE_URL`: Art Institute API base URL. Default: `https://api.artic.edu/api/v1`
- `BASIC_AUTH_USERNAME`: Basic Auth username. Default: `admin`
- `BASIC_AUTH_PASSWORD`: Basic Auth password. Default: `secret`

## Example Requests

Create a project with places:

First, search for places from the Art Institute of Chicago API:

```bash
curl -u admin:secret "http://127.0.0.1:8000/external-places/search?q=monet&limit=5"
```

Use one of the returned `external_id` values when creating a project:

```bash
curl -X POST http://127.0.0.1:8000/projects \
  -u admin:secret \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Chicago museum trip",
    "description": "Places to see during the visit",
    "start_date": "2026-07-01",
    "places": [
      { "external_id": "129884", "notes": "Must see" }
    ]
  }'
```

Add a place:

```bash
curl -X POST http://127.0.0.1:8000/projects/1/places \
  -u admin:secret \
  -H "Content-Type: application/json" \
  -d '{ "external_id": "14572", "notes": "Check gallery location" }'
```

Mark a place as visited:

```bash
curl -X PATCH http://127.0.0.1:8000/projects/1/places/1 \
  -u admin:secret \
  -H "Content-Type: application/json" \
  -d '{ "visited": true }'
```

## Endpoints

- `GET /external-places/search?q=monet&limit=5`
- `POST /projects`
- `GET /projects?completed=false&offset=0&limit=50`
- `GET /projects/{project_id}`
- `PATCH /projects/{project_id}`
- `DELETE /projects/{project_id}`
- `POST /projects/{project_id}/places`
- `GET /projects/{project_id}/places`
- `GET /projects/{project_id}/places/{place_id}`
- `PATCH /projects/{project_id}/places/{place_id}`

Swagger UI at `/docs` can be used instead of a Postman collection.
