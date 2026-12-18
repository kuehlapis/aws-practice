import json

from src.api import handler


def event(method, path, user=None, file_id=None):
    return {
        "httpMethod": method,
        "path": path,
        "headers": {"x-user-id": user} if user is not None else {},
        "pathParameters": {"file_id": file_id} if file_id else None,
    }


def test_create_returns_link_and_pending():
    created = handler(event("POST", "/files", user="alice"), None)
    assert created["statusCode"] == 201
    body = json.loads(created["body"])
    assert body["file_id"]
    assert body["upload_url"].startswith("http")

    file_id = body["file_id"]
    get = event("GET", f"/files/{file_id}", user="alice", file_id=file_id)
    status = handler(get, None)
    assert status["statusCode"] == 200
    assert json.loads(status["body"])["status"] == "pending"


def test_other_user_gets_404():
    created = handler(event("POST", "/files", user="alice"), None)
    file_id = json.loads(created["body"])["file_id"]

    resp = handler(event("GET", f"/files/{file_id}", user="bob", file_id=file_id), None)
    assert resp["statusCode"] == 404


def test_had_user_id_400():
    for user in (None, "", "a/b"):
        resp = handler(event("POST", "/files", user=user), None)
        assert resp["statusCode"] == 400, f"user={user!r}"
