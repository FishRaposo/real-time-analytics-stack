from unittest.mock import MagicMock, patch


def test_events_endpoint():
    mock_db = MagicMock()
    mock_redis = MagicMock()
    mock_redis.ping.return_value = True

    with (
        patch("services.api.src.main.db_manager", mock_db),
        patch("services.api.src.main.redis_manager", mock_redis),
    ):
        from fastapi.testclient import TestClient

        from services.api.src.main import app

        with TestClient(app) as client:
            response = client.post(
                "/events",
                json={
                    "event_name": "test_event",
                    "user_id": "user_1",
                    "timestamp": 123456.78,
                },
            )
            assert response.status_code == 200
            assert response.json()["status"] == "event_ingested"


def test_health_endpoint():
    mock_db = MagicMock()
    mock_redis = MagicMock()
    mock_redis.ping.return_value = True

    with (
        patch("services.api.src.main.db_manager", mock_db),
        patch("services.api.src.main.redis_manager", mock_redis),
    ):
        from fastapi.testclient import TestClient

        from services.api.src.main import app

        with TestClient(app) as client:
            response = client.get("/health")
            assert response.status_code == 200
            assert "status" in response.json()
