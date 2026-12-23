from hashlib import sha256

import pytest
from fastapi.testclient import TestClient
from redis import Redis

from url_shortener.app import app
from url_shortener.repository import MAX_CODE_ATTEMPTS

TEST_REDIS_URL = "redis://localhost:6380/15"
URL = "https://example.org/"
CODE = sha256(URL.encode("utf-8")).hexdigest()[:6]


@pytest.fixture
def redis_db():
    with Redis.from_url(TEST_REDIS_URL, decode_responses=True) as redis:
        redis.flushdb()
        yield redis


@pytest.fixture
def client(monkeypatch, redis_db):
    monkeypatch.setenv("REDIS_URL", TEST_REDIS_URL)
    monkeypatch.setenv("BASE_URL", "http://localhost:8080")
    with TestClient(app, follow_redirects=False) as test_client:
        yield test_client


def test_create_and_lookup(client):
    created = client.post("/links", json={"url": "https://example.org"})
    assert created.status_code == 201
    assert created.json() == {"code": CODE, "short_url": f"http://localhost:8080/{CODE}"}

    found = client.get(f"/links/{CODE}")
    assert found.status_code == 200
    assert found.json() == {"code": CODE, "url": URL}


def test_redirect(client):
    created = client.post("/links", json={"url": URL})
    assert created.status_code == 201

    response = client.get(f"/{created.json()['code']}")
    assert response.status_code == 307
    assert response.headers["Location"] == URL


@pytest.mark.parametrize("payload", [{}, {"url": "example"}, {"url": "ftp://example.org/"}])
def test_invalid_url(client, payload):
    assert client.post("/links", json=payload).status_code == 422


@pytest.mark.parametrize("path", ["/links/unknown", "/unknown"])
def test_unknown_code(client, path):
    assert client.get(path).status_code == 404


def test_repeated_request(client):
    first = client.post("/links", json={"url": URL})
    second = client.post("/links", json={"url": URL})
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()


def test_collision(client, redis_db):
    original_url = "https://example.com/"
    redis_db.set(f"link:{CODE}", original_url)

    created = client.post("/links", json={"url": URL})
    assert created.status_code == 201
    code = created.json()["code"]
    assert code == f"{CODE}-1"

    found = client.get(f"/links/{code}")
    assert found.status_code == 200
    assert found.json() == {"code": code, "url": URL}
    assert redis_db.get(f"link:{CODE}") == original_url
    assert client.post("/links", json={"url": URL}).json() == created.json()


def test_exhausted_codes(client, redis_db):
    codes = [CODE, *(f"{CODE}-{suffix}" for suffix in range(1, MAX_CODE_ATTEMPTS))]
    occupied = {f"link:{code}": "https://example.com/" for code in codes}
    redis_db.mset(occupied)

    assert client.post("/links", json={"url": URL}).status_code == 503
    assert redis_db.mget(list(occupied)) == list(occupied.values())


def test_api_documentation(client):
    assert client.get("/docs").status_code == 200
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert set(response.json()["paths"]) == {"/links", "/links/{code}", "/{code}"}
