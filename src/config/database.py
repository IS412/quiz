"""Database configuration placeholder for future use."""

from dataclasses import dataclass


@dataclass
class DatabaseConfig:
    """Basic placeholder config for future database integration."""

    dsn: str = ""


def get_database_config() -> DatabaseConfig:
    """Return placeholder database configuration."""

    return DatabaseConfig()
