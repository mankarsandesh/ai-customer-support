from fastapi.testclient import TestClient

from app import main


def client(monkeypatch, password="s3cret"):
    if password is not None:
        monkeypatch.setenv("DASHBOARD_PASSWORD", password)
    main.get_settings.cache_clear()
    return TestClient(main.app)


def test_health_is_public(monkeypatch):
    assert client(monkeypatch).get("/health").json() == {"status": "ok"}


def test_api_requires_login(monkeypatch):
    c = client(monkeypatch)
    assert c.get("/api/login").status_code == 401
    assert c.get("/api/login", auth=("admin", "wrong")).status_code == 401
    assert c.get("/api/login", auth=("admin", "s3cret")).status_code == 200


def test_empty_password_rejects_everyone(monkeypatch):
    c = client(monkeypatch, password=None)
    assert c.get("/api/login", auth=("admin", "")).status_code == 401


def test_tickets_and_kb_update(monkeypatch):
    monkeypatch.setattr(main.db, "list_tickets", lambda limit: [{"id": 1}])
    monkeypatch.setattr(main.db, "update_kb_entry",
                        lambda i, content: {"id": i, "content": content} if i == 1 else None)
    c = client(monkeypatch)
    auth = ("admin", "s3cret")
    assert c.get("/api/tickets", auth=auth).json() == [{"id": 1}]
    assert c.put("/api/knowledge-base/1", json={"content": "x"}, auth=auth).json()["content"] == "x"
    assert c.put("/api/knowledge-base/2", json={"content": "x"}, auth=auth).status_code == 404
