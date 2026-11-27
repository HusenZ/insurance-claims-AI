"""API tests. The LangGraph workflow is replaced with a stub, so no LLM is called."""

import pytest
from fastapi.testclient import TestClient

import api.routes as routes
from main import app
from tests.conftest import make_result


class StubGraph:
    """Stands in for the compiled LangGraph app."""

    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    async def ainvoke(self, state):
        self.calls.append(state)
        if self.error:
            raise self.error
        return self.result


@pytest.fixture
def client(store, monkeypatch):
    app.dependency_overrides[routes.get_store] = lambda: store
    yield TestClient(app)
    app.dependency_overrides.clear()


def use_graph(monkeypatch, **kwargs):
    stub = StubGraph(**kwargs)
    monkeypatch.setattr(routes, "app_graph", stub)
    return stub


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_process_stores_claim_and_returns_id(client, monkeypatch, store):
    stub = use_graph(monkeypatch, result=make_result())

    resp = client.post("/claims/process", json={"raw_claim": "My car was hit"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "decided"
    assert body["decision"] == "approved"
    assert stub.calls[0]["raw_claim"] == "My car was hit"
    assert store.get(body["claim_id"])["raw_claim"] == "My car was hit"


def test_process_workflow_error_returns_500_and_stores_nothing(client, monkeypatch, store):
    use_graph(monkeypatch, error=RuntimeError("LLM down"))

    resp = client.post("/claims/process", json={"raw_claim": "x"})

    assert resp.status_code == 500
    assert "LLM down" in resp.json()["detail"]
    assert store.list() == []


def test_get_claim_detail(client, monkeypatch):
    use_graph(monkeypatch, result=make_result())
    claim_id = client.post("/claims/process", json={"raw_claim": "raw"}).json()["claim_id"]

    resp = client.get(f"/claims/{claim_id}")

    assert resp.status_code == 200
    body = resp.json()
    assert body["claim_id"] == claim_id
    assert body["raw_claim"] == "raw"
    assert body["review_history"] == []


def test_get_unknown_claim_is_404(client):
    assert client.get("/claims/missing").status_code == 404


def test_list_claims_with_status_filter(client, monkeypatch):
    use_graph(monkeypatch, result=make_result())
    client.post("/claims/process", json={"raw_claim": "a"})
    use_graph(monkeypatch, result=make_result(needs_human_review=True))
    pending_id = client.post("/claims/process", json={"raw_claim": "b"}).json()["claim_id"]

    all_items = client.get("/claims").json()["items"]
    assert len(all_items) == 2

    pending = client.get("/claims", params={"status": "pending_review"}).json()["items"]
    assert [item["claim_id"] for item in pending] == [pending_id]


@pytest.mark.parametrize(
    "params",
    [{"status": "bogus"}, {"limit": 0}, {"limit": 101}, {"offset": -1}],
)
def test_list_claims_rejects_bad_params(client, params):
    assert client.get("/claims", params=params).status_code == 422


def test_review_flow(client, monkeypatch):
    use_graph(monkeypatch, result=make_result(needs_human_review=True, decision="partial"))
    claim_id = client.post("/claims/process", json={"raw_claim": "x"}).json()["claim_id"]

    resp = client.post(
        f"/claims/{claim_id}/review",
        json={"reviewer": "adjuster-1", "decision": "approved", "payout_amount": 5000, "note": "ok"},
    )

    assert resp.status_code == 200
    assert resp.json()["status"] == "reviewed"
    assert resp.json()["payout_amount"] == 5000

    detail = client.get(f"/claims/{claim_id}").json()
    assert detail["human_decision"] == "approved"
    assert detail["review_history"][0]["previous_decision"] == "partial"


def test_review_conflicts_return_409(client, monkeypatch):
    use_graph(monkeypatch, result=make_result())
    claim_id = client.post("/claims/process", json={"raw_claim": "x"}).json()["claim_id"]

    resp = client.post(
        f"/claims/{claim_id}/review",
        json={"reviewer": "adjuster-1", "decision": "approved", "payout_amount": 1},
    )
    assert resp.status_code == 409


def test_review_unknown_claim_is_404(client):
    resp = client.post(
        "/claims/missing/review",
        json={"reviewer": "adjuster-1", "decision": "approved", "payout_amount": 1},
    )
    assert resp.status_code == 404


def test_review_body_validation(client):
    resp = client.post(
        "/claims/any/review",
        json={"reviewer": "", "decision": "approved", "payout_amount": -5},
    )
    assert resp.status_code == 422
