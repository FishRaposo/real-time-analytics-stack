import os
import sys

sys.path.insert(
    0,
    os.path.abspath(
        os.path.join(os.path.dirname(__file__), "../services/api/src")
    ),
)

from fastapi.testclient import TestClient
from main import app


def main():
    client = TestClient(app)
    print("--- Sending telemetry events to Analytics Stack API ---")
    response = client.post("/events", json={
        "event_name": "repo_demo_started",
        "user_id": "tester_123",
        "timestamp": 1717888888.0
    })
    print("API Response:", response.json())

if __name__ == "__main__":
    main()
