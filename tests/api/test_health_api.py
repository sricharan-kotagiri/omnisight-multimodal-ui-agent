"""Tests for FastAPI health check and home endpoints."""
import pytest
from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)


def test_home_endpoint():
    """Verify GET / returns 200 with status active."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "active"
    assert "OmniSight" in data.get("message", "")


def test_health_check_endpoint():
    """Verify GET /health returns 200 with status healthy."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "healthy"
