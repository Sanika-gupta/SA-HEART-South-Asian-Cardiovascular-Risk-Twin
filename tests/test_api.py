"""Tests for FastAPI backend endpoints."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    from app.backend.main import app

    with TestClient(app) as c:
        yield c


class TestHealthEndpoint:
    def test_health_returns_200(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert isinstance(data["models_loaded"], bool)


class TestScoreEndpoint:
    def test_valid_patient_scores_successfully(self, client):
        resp = client.post("/api/score", json={
            "age": 55, "sex": 1, "sbp": 140, "dbp": 85, "bmi": 25,
            "smoking": 0, "diabetes": 0,
        })
        if Path("artifacts/nhanes_cox_model.pkl").exists():
            assert resp.status_code == 200
            data = resp.json()
            assert "nhanes_transfer" in data["models"]
            assert "who_chart" in data["models"]
            assert 0 <= data["primary_risk"] <= 1
        else:
            assert resp.status_code == 503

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
    def test_valid_nonlab_lookup_with_bmi_query(self, client):
        resp = client.get("/api/who/55/M/150/true?bmi=28")
        assert resp.status_code == 200
        data = resp.json()
        assert "risk_10yr" in data
        assert data["risk_10yr"] > 0
        assert data["bmi"] == 28.0
        assert "Non-Laboratory" in data["source"]

    def test_compat_route_numeric_bmi(self, client):
        resp = client.get("/api/who/55/M/150/true/28")
        assert resp.status_code == 200
        assert resp.json()["bmi"] == 28.0

    def test_out_of_range_age(self, client):
        resp = client.get("/api/who/30/M/140/false?bmi=25")
        assert resp.status_code == 400


class TestWhatIfEndpoint:
    def test_valid_whatif_both_engines(self, client):
        resp = client.post("/api/whatif", json={
            "patient": {
                "age": 55, "sex": 1, "sbp": 160, "dbp": 95, "bmi": 28, "smoking": 1, "diabetes": 0,
            },
            "interventions": ["bp_reduction", "smoking_cessation"],
            "bp_reduction_mmhg": 20,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "who_hr_engine" in data
        assert data["who_hr_engine"]["projected_risk"] < data["who_hr_engine"]["baseline_risk"]
        if Path("artifacts/nhanes_cox_model.pkl").exists():
            assert "nhanes_cox_engine" in data
            assert data["nhanes_cox_engine"]["projected_risk"] < data["nhanes_cox_engine"]["baseline_risk"]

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
