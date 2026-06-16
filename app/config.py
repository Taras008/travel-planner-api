from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./travel_planner.db"
    art_api_base_url: str = "https://api.artic.edu/api/v1"
    basic_auth_username: str = "admin"
    basic_auth_password: str = "secret"


settings = Settings()
