import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["FREE_PM_DB"] = "/tmp/test_pm.db"
if os.path.exists("/tmp/test_pm.db"):
    os.remove("/tmp/test_pm.db")
from fastapi.testclient import TestClient
from app.main import app, STATUSES

client = TestClient(app)

def setup_module():
    # seed via API
    ws = client.post("/api/workspaces", json={"name": "Test WS"}).json()
    setup_module.ws_id = ws["id"]
    p = client.post("/api/projects", json={"workspace_id": ws["id"], "name": "Alpha", "description": "d"}).json()
    setup_module.proj_id = p["id"]
    setup_module.task = client.post("/api/tasks", json={"project_id": p["id"], "title": "First task", "priority": "High", "assignee": "Shakhar", "due_date": "2026-12-10", "tags": ["dev"]}).json()

def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}

def test_homepage():
    r = client.get("/")
    assert r.status_code == 200
    assert "Free Project Manager" in r.text
    assert "Kanban" in r.text

def test_create_workspace_and_project():
    assert setup_module.ws_id > 0
    assert setup_module.proj_id > 0
    assert client.get("/api/workspaces").json()[0]["name"] == "Test WS"

def test_create_task_validation():
    r = client.post("/api/tasks", json={"project_id": setup_module.proj_id, "title": "Bad", "status": "Wrong"})
    assert r.status_code == 400
    r = client.post("/api/tasks", json={"project_id": 99999, "title": "Nope"})
    assert r.status_code == 404

def test_list_and_filter_tasks():
    tasks = client.get(f"/api/tasks?project_id={setup_module.proj_id}").json()
    assert len(tasks) >= 1
    assert client.get("/api/tasks?status=Todo").json()
    assert client.get("/api/tasks?assignee=Shakhar").json()

def test_move_task_status():
    tid = setup_module.task["id"]
    r = client.patch(f"/api/tasks/{tid}", json={"status": "In Progress"})
    assert r.status_code == 200 and r.json()["status"] == "In Progress"
    r = client.patch(f"/api/tasks/{tid}", json={"status": "Bogus"})
    assert r.status_code == 400

def test_subtasks_and_comments():
    tid = setup_module.task["id"]
    s = client.post(f"/api/tasks/{tid}/subtasks", json={"title": "Step 1"}).json()
    assert s["title"] == "Step 1"
    assert client.patch(f"/api/subtasks/{s['id']}", params={"done": True}).json()["done"] is True
    cm = client.post(f"/api/tasks/{tid}/comments", json={"author": "Shakhar", "body": "Looks good"}).json()
    assert cm["body"] == "Looks good"
    t = client.get(f"/api/tasks?project_id={setup_module.proj_id}").json()[0]
    assert len(t["subtasks"]) >= 1 and len(t["comments"]) >= 1

def test_time_tracking():
    tid = setup_module.task["id"]
    assert client.post(f"/api/tasks/{tid}/timer/start").status_code == 200
    assert client.post(f"/api/tasks/{tid}/timer/start").status_code == 409  # already running
    r = client.post(f"/api/tasks/{tid}/timer/stop")
    assert r.status_code == 200
    assert client.post(f"/api/tasks/{tid}/timer/stop").status_code == 409  # none running

def test_goals():
    g = client.post("/api/goals", json={"workspace_id": setup_module.ws_id, "title": "Ship 10", "target": 10, "progress": 3}).json()
    assert g["progress"] == 3
    assert client.patch(f"/api/goals/{g['id']}", params={"progress": 5}).json()["progress"] == 5
    assert len(client.get("/api/goals").json()) >= 1

def test_dashboard():
    d = client.get("/api/dashboard").json()
    assert d["total_tasks"] >= 1
    assert set(d["by_status"].keys()) == set(STATUSES)
    assert "workload" in d and d["workload"].get("Shakhar", 0) >= 1

def test_delete_task():
    t = client.post("/api/tasks", json={"project_id": setup_module.proj_id, "title": "Temp"}).json()
    assert client.delete(f"/api/tasks/{t['id']}").json()["deleted"] == t["id"]
    assert client.delete("/api/tasks/999999").status_code == 404
