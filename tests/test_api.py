"""Tests for FastAPI backend endpoints."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    from app.backend.main import app
    return TestClient(app)


class TestHealthEndpoint:
    def test_health_returns_200(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestScoreEndpoint:
    def test_valid_patient_returns_200_or_503(self, client):
        resp = client.post("/api/score", json={
            "age": 55, "sex": 1, "sbp": 140, "dbp": 85, "bmi": 25,
            "smoking": 0, "diabetes": 0,
        })
        # 503 if models not loaded (no artifacts), 200 if loaded
        assert resp.status_code in (200, 503)

    def test_invalid_age_returns_422(self, client):
        resp = client.post("/api/score", json={
            "age": 15, "sex": 1, "sbp": 140, "dbp": 85, "bmi": 25,
        })
        assert resp.status_code == 422

    def test_invalid_sbp_returns_422(self, client):
        resp = client.post("/api/score", json={
            "age": 55, "sex": 1, "sbp": 500, "dbp": 85, "bmi": 25,
        })
        assert resp.status_code == 422

    def test_missing_required_field_returns_422(self, client):
        resp = client.post("/api/score", json={
            "age": 55, "sex": 1,
        })
        assert resp.status_code == 422

    def test_optional_fields_accepted(self, client):
        resp = client.post("/api/score", json={
            "age": 55, "sex": 1, "sbp": 140, "dbp": 85, "bmi": 25,
            "smoking": 0, "diabetes": 0,
            "total_cholesterol": 220, "hdl": 55,
        })
        assert resp.status_code in (200, 503)


class TestWHOEndpoint:
    def test_valid_lookup(self, client):
        resp = client.get("/api/who/55/M/150/true/false")
        assert resp.status_code == 200
        data = resp.json()
        assert "risk_10yr" in data
        assert data["risk_10yr"] > 0

    def test_out_of_range_age(self, client):
        resp = client.get("/api/who/30/M/140/false/false")
        assert resp.status_code == 400


class TestWhatIfEndpoint:
    def test_valid_whatif(self, client):
        resp = client.post("/api/whatif", json={
            "patient": {
                "age": 55, "sex": 1, "sbp": 160, "smoking": 1, "diabetes": 0,
            },
            "interventions": ["bp_reduction", "smoking_cessation"],
            "bp_reduction_mmhg": 20,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "who_hr_engine" in data

    def test_empty_interventions(self, client):
        resp = client.post("/api/whatif", json={
            "patient": {
                "age": 55, "sex": 1, "sbp": 140, "smoking": 0, "diabetes": 0,
            },
            "interventions": [],
        })
        assert resp.status_code == 200


class TestComparisonEndpoint:
    def test_comparison_returns_200(self, client):
        resp = client.get("/api/comparison")
        assert resp.status_code == 200


class TestGeneticsEndpoint:
    def test_genetics_returns_200(self, client):
        resp = client.get("/api/genetics")
        assert resp.status_code == 200
