from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Smart Roster Management System"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/smart_roster_management"
    sqlalchemy_echo: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
