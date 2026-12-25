"""Tests for spending prediction, anomaly detection, dismiss persistence, and insights."""

from conftest import register_and_get_headers


def test_prediction_and_anomaly_detection_via_demo_mode(client):
    headers, _ = register_and_get_headers(client, "ml@example.com", "MlPass1234")

    # Empty state returns safe zero prediction
    empty_pred = client.get("/api/v1/analytics/predictions", headers=headers).json()
    assert empty_pred["confidence_label"] == "insufficient_data"
    assert empty_pred["predicted_spend"] == 0.0

    # Load clearly labelled demo dataset (6 months + outlier spike)
    loaded = client.post("/api/v1/auth/demo/load", headers=headers)
    assert loaded.status_code == 200
    assert loaded.json()["loaded"] is True

    pred = client.get("/api/v1/analytics/predictions", headers=headers).json()
    assert pred["months_analyzed"] >= 5
    assert pred["predicted_spend"] > 0
    assert pred["lower_bound"] <= pred["predicted_spend"] <= pred["upper_bound"]
    assert pred["method"] == "ridge_regression_ewma_blend"

    anoms = client.get("/api/v1/analytics/anomalies", headers=headers).json()
    assert anoms["count"] >= 1
    first_id = anoms["items"][0]["id"]
    assert anoms["items"][0]["anomaly_reason"]

    # Dismiss persists across re-scans
    assert client.post(f"/api/v1/analytics/anomalies/{first_id}/dismiss", headers=headers).status_code == 200
    client.post("/api/v1/analytics/anomalies/detect", headers=headers)
    after_ids = [t["id"] for t in client.get("/api/v1/analytics/anomalies", headers=headers).json()["items"]]
    assert first_id not in after_ids

    # Insights reflect actual calculated data
    ins = client.get("/api/v1/analytics/insights", headers=headers).json()
    assert len(ins["insights"]) >= 2

    # Clearing demo data leaves account clean
    clr = client.post("/api/v1/auth/demo/clear", headers=headers)
    assert clr.status_code == 200
    assert client.get("/api/v1/transactions", headers=headers).json()["total"] == 0
