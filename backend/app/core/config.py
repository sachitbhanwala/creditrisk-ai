from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///creditrisk.db"
    artifacts_dir: Path = Path("artifacts")
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_batch_bytes: int = Field(default=262_144, ge=1024)
    max_batch_rows: int = Field(default=200, ge=1, le=1000)
    monitoring_days: int = Field(default=30, ge=1, le=365)
    monitoring_sample_limit: int = Field(default=5000, ge=10)
    psi_min_observations: int = Field(default=100, ge=10)
    psi_warning: float = Field(default=0.1, gt=0)
    psi_critical: float = Field(default=0.25, gt=0)

    @field_validator("database_url", mode="before")
    @classmethod
    def postgres_driver(cls, value: str) -> str:
        for scheme in ("postgres://", "postgresql://"):
            if value.startswith(scheme):
                return "postgresql+psycopg://" + value.removeprefix(scheme)
        return value

    @model_validator(mode="after")
    def verify_monitoring(self):
        if (
            self.psi_critical <= self.psi_warning
            or self.psi_min_observations > self.monitoring_sample_limit
        ):
            raise ValueError("Monitoring thresholds or sample limits are inconsistent")
        return self
