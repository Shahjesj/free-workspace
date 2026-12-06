import os
import sys

os.environ["FREE_WORKSPACE_DB"] = "sqlite:///./test_workspace.db"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from fastapi.testclient import TestClient

from app.database import Base, get_engine


@pytest.fixture(scope="module")
def client():
    if os.path.exists("test_workspace.db"):
        os.remove("test_workspace.db")
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    from app.main import app
    with TestClient(app) as c:
        yield c
    if os.path.exists("test_workspace.db"):
        os.remove("test_workspace.db")


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_create_and_get_page(client):
    r = client.post("/api/pages", json={"title": "Test Page", "icon": "🧪", "tags": "test,demo"})
    assert r.status_code == 201
    pid = r.json()["id"]
    got = client.get(f"/api/pages/{pid}").json()
    assert got["title"] == "Test Page"
    assert got["tags"] == "test,demo"
    assert got["blocks"] == []


def test_nested_pages(client):
    parent = client.post("/api/pages", json={"title": "Parent"}).json()
    child = client.post("/api/pages", json={"title": "Child", "parent_id": parent["id"]}).json()
    assert child["parent_id"] == parent["id"]
    kids = client.get(f"/api/pages?parent_id={parent['id']}").json()
    assert any(p["id"] == child["id"] for p in kids)


def test_blocks_all_types(client):
    page = client.post("/api/pages", json={"title": "Blocks"}).json()
    pid = page["id"]
    for btype in ["h1", "h2", "h3", "text", "todo", "bullet", "numbered", "quote", "code", "divider"]:
        r = client.post(f"/api/pages/{pid}/blocks",
                        json={"type": btype, "content": f"sample {btype}"})
        assert r.status_code == 201, btype
    got = client.get(f"/api/pages/{pid}").json()
    assert len(got["blocks"]) == 10
    assert got["blocks"][0]["type"] == "h1"


def test_block_invalid_type_rejected(client):
    page = client.post("/api/pages", json={"title": "Bad"}).json()
    r = client.post(f"/api/pages/{page['id']}/blocks", json={"type": "video", "content": "x"})
    assert r.status_code == 400


def test_todo_toggle(client):
    page = client.post("/api/pages", json={"title": "Todos"}).json()
    b = client.post(f"/api/pages/{page['id']}/blocks",
                    json={"type": "todo", "content": "Buy milk"}).json()
    assert b["checked"] is False
    updated = client.put(f"/api/blocks/{b['id']}", json={"checked": True}).json()
    assert updated["checked"] is True


def test_tasks_and_kanban(client):
    t = client.post("/api/tasks", json={"title": "Ship it", "status": "todo",
                                        "priority": "high", "due_date": "2026-12-10"}).json()
    assert t["status"] == "todo"
    k = client.get("/api/kanban").json()
    assert any(x["id"] == t["id"] for x in k["todo"])
    moved = client.put(f"/api/tasks/{t['id']}", json={"status": "done"}).json()
    assert moved["status"] == "done"
    k2 = client.get("/api/kanban").json()
    assert any(x["id"] == t["id"] for x in k2["done"])


def test_task_invalid_status_rejected(client):
    r = client.post("/api/tasks", json={"title": "Bad", "status": "flying"})
    assert r.status_code == 400


def test_tables_and_rows(client):
    t = client.post("/api/tables", json={"name": "Projects", "columns": "Name,Status,Owner"}).json()
    r = client.post(f"/api/tables/{t['id']}/rows",
                    json={"data": {"Name": "Website", "Status": "Active", "Owner": "Shakhar"}})
    assert r.status_code == 201
    got = client.get(f"/api/tables/{t['id']}").json()
    assert got["rows"][0]["data"]["Name"] == "Website"


def test_search(client):
    client.post("/api/pages", json={"title": "Searchable Banana Page", "tags": "fruit"})
    r = client.get("/api/search?q=Banana").json()
    assert any(p["title"] == "Searchable Banana Page" for p in r["pages"])


def test_templates(client):
    templates = client.get("/api/templates").json()
    assert len(templates) >= 3
    keys = {t["key"] for t in templates}
    assert {"meeting-notes", "project-plan", "daily-journal"} <= keys
    page = client.post("/api/templates/meeting-notes/create").json()
    assert page["title"] == "Meeting Notes"
    assert len(page["blocks"]) >= 5


def test_export_markdown(client):
    page = client.post("/api/pages", json={"title": "Export Me"}).json()
    client.post(f"/api/pages/{page['id']}/blocks", json={"type": "h1", "content": "Hello"})
    client.post(f"/api/pages/{page['id']}/blocks", json={"type": "todo", "content": "Done thing", "checked": True})
    r = client.get(f"/api/pages/{page['id']}/export?format=markdown")
    assert r.status_code == 200
    assert "# Export Me" in r.text
    assert "- [x] Done thing" in r.text


def test_export_pdf(client):
    page = client.post("/api/pages", json={"title": "PDF Me"}).json()
    client.post(f"/api/pages/{page['id']}/blocks", json={"type": "text", "content": "Hello PDF"})
    r = client.get(f"/api/pages/{page['id']}/export?format=pdf")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content[:4] == b"%PDF"


def test_export_pdf_emoji_title(client):
    # Regression: emoji in the title used to break Content-Disposition (latin-1)
    page = client.post("/api/pages", json={"title": "🏠 Emoji Home"}).json()
    client.post(f"/api/pages/{page['id']}/blocks", json={"type": "text", "content": "Hello"})
    r = client.get(f"/api/pages/{page['id']}/export?format=pdf")
    assert r.status_code == 200
    assert r.content[:4] == b"%PDF"


def test_delete_page(client):
    page = client.post("/api/pages", json={"title": "Gone"}).json()
    assert client.delete(f"/api/pages/{page['id']}").status_code == 200
    assert client.get(f"/api/pages/{page['id']}").status_code == 404


def test_stats(client):
    s = client.get("/api/stats").json()
    assert s["pages"] >= 5
    assert s["tasks"] >= 1
