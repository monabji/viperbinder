"""API tests. Run with:  pytest -q api/test_api.py

The tests read the real exported atlas, so they also act as a schema check on
data/candidates.json. They do not need AWS: the shortlist falls back to memory
when SHORTLIST_TABLE is unset.
"""

from __future__ import annotations

import os

os.environ.pop("SHORTLIST_TABLE", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["candidates"] >= 1
    assert body["storage"] == "memory"


def test_targets_three_species_five_targets():
    r = client.get("/targets")
    assert r.status_code == 200
    body = r.json()
    assert len(body["species"]) == 3
    assert len(body["targets"]) == 5
    for t in body["targets"]:
        assert t["structure"]["file"]
        assert 3 <= len(t["hotspots"]) <= 8
        assert "hotspot_rationale" in t


def test_candidates_default_and_sorted():
    r = client.get("/candidates")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == len(body["candidates"])
    scores = [c["final_score"] for c in body["candidates"]]
    assert scores == sorted(scores, reverse=True)


def test_candidates_filter_target_and_limits():
    r = client.get("/candidates", params={"target": "daboia_pla2", "max_length": 90, "limit": 5})
    assert r.status_code == 200
    body = r.json()
    assert len(body["candidates"]) <= 5
    assert body["count"] >= len(body["candidates"])
    for c in body["candidates"]:
        assert c["target_id"] == "daboia_pla2"
        assert c["length"] <= 90


def test_unknown_target_404():
    r = client.get("/candidates", params={"target": "not_a_toxin"})
    assert r.status_code == 404


def test_invalid_query_422():
    assert client.get("/candidates", params={"min_binding": 2}).status_code == 422
    assert client.get("/candidates", params={"limit": 0}).status_code == 422


def test_candidate_detail_and_matrix():
    listed = client.get("/candidates", params={"limit": 1}).json()["candidates"][0]
    r = client.get(f'/candidate/{listed["id"]}')
    assert r.status_code == 200
    body = r.json()
    assert body["candidate"]["id"] == listed["id"]
    assert body["cross_reactivity"]["scores"][listed["target_id"]] is not None
    assert len(body["cross_reactivity"]["scores"]) == len(client.get("/cross_reactivity").json()["columns"])


def test_candidate_404():
    assert client.get("/candidate/VB-999").status_code == 404


def test_shortlist_roundtrip():
    ids = [c["id"] for c in client.get("/candidates", params={"limit": 3}).json()["candidates"]]
    r = client.post("/shortlist", json={"candidate_ids": ids})
    assert r.status_code == 201
    body = r.json()
    assert body["candidate_ids"] == ids
    assert body["storage"] == "memory"
    got = client.get(f'/shortlist/{body["id"]}')
    assert got.status_code == 200
    assert got.json()["candidate_ids"] == ids


def test_shortlist_deduplicates_and_caps():
    ids = [c["id"] for c in client.get("/candidates", params={"limit": 3}).json()["candidates"]]
    r = client.post("/shortlist", json={"candidate_ids": ids + ids})
    assert r.status_code == 201
    assert r.json()["candidate_ids"] == ids
    too_many = [c["id"] for c in client.get("/candidates").json()["candidates"]][:11]
    assert client.post("/shortlist", json={"candidate_ids": too_many}).status_code == 422


def test_shortlist_rejects_unknown():
    r = client.post("/shortlist", json={"candidate_ids": ["VB-999"]})
    assert r.status_code == 422
    assert "unknown" in r.json()["detail"]


def test_shortlist_404():
    assert client.get("/shortlist/does-not-exist").status_code == 404


def test_cors_preflight():
    r = client.options(
        "/candidates",
        headers={"Origin": "https://example.com", "Access-Control-Request-Method": "GET"},
    )
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") in ("*", "https://example.com")


def test_meta_caveat_present():
    body = client.get("/meta").json()
    assert "Computational candidates only" in body["caveat"]
