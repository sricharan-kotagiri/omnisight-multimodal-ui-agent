"""Tests for FastAPI build webhook and runs endpoints."""
import pytest
from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)


def test_list_runs_endpoint():
    """Verify GET /runs returns a 200 list."""
    response = client.get("/runs")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_get_nonexistent_run():
    """Verify GET /runs/{invalid_id} returns 404."""
    response = client.get("/runs/nonexistent-run-id-9999")
    assert response.status_code == 404


def test_webhook_build_validation():
    """Verify POST /webhooks/build returns 422 on empty body."""
    response = client.post("/webhooks/build", json={})
    assert response.status_code == 422
