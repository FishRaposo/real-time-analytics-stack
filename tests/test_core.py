"""Smoke tests: every core module imports cleanly and the app boots offline."""


def test_all_modules_import():
    from services.api.src import (  # noqa: F401
        aggregator,
        alerts,
        config,
        db,
        main,
        models,
        persistence,
        query,
        schemas,
        stream,
        worker,
    )


def test_app_metadata():
    from services.api.src.main import app

    assert app.title == "real-time-analytics-stack"
    paths = {route.path for route in app.routes}
    for expected in (
        "/events",
        "/events/batch",
        "/query/aggregates",
        "/query/recent",
        "/query/events/{event_name}",
        "/alerts",
        "/replay",
        "/ws/live",
        "/metrics",
        "/health",
    ):
        assert expected in paths


def test_config_defaults():
    from services.api.src.config import AppConfig

    config = AppConfig()
    assert config.APP_NAME == "real-time-analytics-stack"
    assert config.BUFFER_MAX_SIZE == 1000
