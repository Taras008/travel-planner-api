# Travel Planner API

## Setup And Run Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API runs at:

```text
http://127.0.0.1:8000
```

Swagger documentation:

```text
http://127.0.0.1:8000/docs
```

Use Basic Auth in Swagger:

```text
username: admin
password: secret
```

## Run With Docker

```bash
docker compose up --build
```

Stop the application:

```bash
docker compose down
```

## Run Tests

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
```

## Environment Variables

- `DATABASE_URL`: database connection URL. Default: `sqlite:///./travel_planner.db`
- `ART_API_BASE_URL`: Art Institute API base URL. Default: `https://api.artic.edu/api/v1`
- `BASIC_AUTH_USERNAME`: API username. Default: `admin`
- `BASIC_AUTH_PASSWORD`: API password. Default: `secret`

## API Documentation

- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`
- Postman collection: `postman/Travel_Planner_API.postman_collection.json`

## Example Requests

Search external places:

```bash
curl -u admin:secret "http://127.0.0.1:8000/external-places/search?q=monet&limit=5"
```

Create a project with places:

```bash
curl -X POST http://127.0.0.1:8000/projects \
  -u admin:secret \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Chicago museum trip",
    "description": "Places to see during the visit",
    "start_date": "2026-07-01",
    "places": [
      {
        "external_id": "129884",
        "notes": "Must see"
      }
    ]
  }'
```

Add a place to a project:

```bash
curl -X POST http://127.0.0.1:8000/projects/1/places \
  -u admin:secret \
  -H "Content-Type: application/json" \
  -d '{
    "external_id": "14572",
    "notes": "Check gallery location"
  }'
```

Mark a place as visited:

```bash
curl -X PATCH http://127.0.0.1:8000/projects/1/places/1 \
  -u admin:secret \
  -H "Content-Type: application/json" \
  -d '{
    "visited": true
  }'
```

List projects:

```bash
curl -u admin:secret "http://127.0.0.1:8000/projects?completed=false&offset=0&limit=50"
```
