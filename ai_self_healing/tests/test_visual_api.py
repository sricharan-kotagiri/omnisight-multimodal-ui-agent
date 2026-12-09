from fastapi.testclient import TestClient

from api.main import app, get_store
from ai_self_healing.run_store import RunStore


def test_decision_rejects_a_run_that_failed_verification(tmp_path, monkeypatch):
    store = RunStore(tmp_path / "runs")
    run = store.create("abc", "http://shop.local")
    run["status"] = "needs_human"
    store.save(run)
    app.dependency_overrides[get_store] = lambda: store
    monkeypatch.setattr(
        "api.main.execute_build",
        lambda run_id, store: store.get(run_id),
    )
    client = TestClient(app)
    try:
        created = client.post(
            "/webhooks/build",
            json={"commit": "build-1", "shop_url": "http://shop.local"},
        )
        assert created.status_code == 200
        listed = client.get("/runs")
        assert listed.status_code == 200
        assert any(item["commit"] == "build-1" for item in listed.json())
        decision = client.post(
            f"/runs/{run['id']}/decision",
            json={"decision": "approve"},
        )
        assert decision.status_code == 409
    finally:
        app.dependency_overrides.clear()
