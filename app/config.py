from dataclasses import dataclass
import os
from sqlalchemy.engine import URL
from cryptography.fernet import Fernet

@dataclass(frozen=True)
class Settings:
    database_url: str | URL
    mfa_key: str
    hosts: tuple[str, ...] = ("localhost", "127.0.0.1")
    absolute_seconds: int = 8 * 3600
    idle_seconds: int = 30 * 60
    mfa_seconds: int = 300
    recovery_seconds: int = 1800

    def __post_init__(self):
        Fernet(self.mfa_key.encode())

    @classmethod
    def from_env(cls):
        url = os.environ.get("DATABASE_URL") or URL.create(
            "postgresql+psycopg", username=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"], host=os.environ.get("DB_HOST", "db"),
            database=os.environ.get("DB_NAME", "mesa"))
        return cls(url, os.environ["MFA_KEY"],
                   tuple(os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")))
