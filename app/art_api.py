from functools import lru_cache

import httpx
from fastapi import HTTPException, status

from app.config import settings


@lru_cache(maxsize=512)
def get_artwork_sync(external_id: str) -> dict:
    url = f"{settings.art_api_base_url}/artworks/{external_id}"
    try:
        response = httpx.get(url, timeout=10.0)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to validate place with Art Institute API",
        ) from exc

    if response.status_code == status.HTTP_404_NOT_FOUND:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Place with external_id={external_id} was not found in Art Institute API",
        )
    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Art Institute API returned an error",
        )

    data = response.json().get("data")
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Place with external_id={external_id} was not found in Art Institute API",
        )
    return data


def validate_place_exists(external_id: str) -> dict:
    return get_artwork_sync(external_id)


@lru_cache(maxsize=256)
def search_artworks_sync(query: str, limit: int = 10) -> list[dict]:
    url = f"{settings.art_api_base_url}/artworks/search"
    params = {
        "q": query,
        "limit": limit,
        "fields": "id,title,artist_title,image_id",
    }
    try:
        response = httpx.get(url, params=params, timeout=10.0)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to search places with Art Institute API",
        ) from exc

    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Art Institute API returned an error",
        )

    return response.json().get("data", [])
