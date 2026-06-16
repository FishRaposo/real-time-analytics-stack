from shared_core.config import BaseAppConfig


class AppConfig(BaseAppConfig):
    """Project-specific configuration extending the shared core settings."""

    APP_NAME: str = "real-time-analytics-stack"

    # Path to the durable JSONL replay log.
    EVENT_LOG_PATH: str = "data/events.jsonl"

    # Maximum events retained in the in-memory ring buffer.
    BUFFER_MAX_SIZE: int = 1000

    # Cadence (seconds) for the Celery aggregation task under beat.
    AGGREGATION_INTERVAL_SECONDS: int = 10
