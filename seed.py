"""Seed Free Project Manager with 1 workspace, 3 projects, 15 tasks, goals."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("FREE_PM_DB", os.path.join(os.path.dirname(__file__), "data.db"))
from app.main import init_db, conn, now
import json

init_db()
with conn() as c:
    if c.execute("SELECT COUNT(*) FROM workspaces").fetchone()[0]:
        print("Already seeded.")
        sys.exit(0)
    c.execute("INSERT INTO workspaces(name,created_at) VALUES(?,?)", ("Shakhar's Workspace", now()))
    ws = 1
    projects = [
        ("Website Redesign", "Rebuild the portfolio site", "#7c5cff"),
        ("Job Hunt 2026", "Track applications and interviews", "#14b8a6"),
        ("Voice Studio Launch", "Ship the voice app", "#f59e0b"),
    ]
    pids = []
    for name, desc, color in projects:
        cur = c.execute("INSERT INTO projects(workspace_id,name,description,color,created_at) VALUES(?,?,?,?,?)", (ws, name, desc, color, now()))
        pids.append(cur.lastrowid)
    tasks = [
        # Website Redesign (5)
        (pids[0], "Design new homepage", "Hero, portfolio grid, contact", "Done", "High", "Shakhar", "2026-12-05", ["design"]),
        (pids[0], "Build project pages", "One page per project", "In Progress", "High", "Shakhar", "2026-12-10", ["dev"]),
        (pids[0], "Write case studies", "3 case studies, 300 words each", "Todo", "Medium", "Shakhar", "2026-12-12", ["writing"]),
        (pids[0], "Add contact form", "FastAPI backend, validation", "Review", "Medium", "Shakhar", "2026-12-08", ["dev"]),
        (pids[0], "SEO check", "Meta tags, sitemap", "Todo", "Low", "Shakhar", "2026-12-15", ["seo"]),
        # Job Hunt (5)
        (pids[1], "Apply to 10 Python jobs", "Backend roles, remote", "In Progress", "Urgent", "Shakhar", "2026-12-07", ["jobs"]),
        (pids[1], "Prepare for interviews", "DSA + system design", "Todo", "High", "Shakhar", "2026-12-14", ["prep"]),
        (pids[1], "Update resume", "Add 50-project portfolio", "Done", "High", "Shakhar", "2026-12-06", ["resume"]),
        (pids[1], "Follow up with Wisetr", "ClickUp form + email", "Review", "Medium", "Shakhar", "2026-12-09", ["followup"]),
        (pids[1], "Mock interview", "With a friend, 1 hour", "Todo", "Medium", "Shakhar", "2026-12-13", ["prep"]),
        # Voice Studio (5)
        (pids[2], "Add voice cloning", "XTTS v2 integration", "Todo", "Urgent", "Shakhar", "2026-12-20", ["ai"]),
        (pids[2], "Fix preview caching", "Pre-installed previews", "Done", "High", "Shakhar", "2026-12-06", ["bug"]),
        (pids[2], "Record demo video", "2-minute walkthrough", "In Progress", "Medium", "Shakhar", "2026-12-11", ["video"]),
        (pids[2], "Write README", "Features + screenshots", "Todo", "Low", "Shakhar", "2026-12-12", ["docs"]),
        (pids[2], "Upload to GitHub", "Public repo, release notes", "Todo", "Medium", "Shakhar", "2026-12-16", ["release"]),
    ]
    tids = []
    for pid, title, desc, status, pri, assignee, due, tags in tasks:
        cur = c.execute("INSERT INTO tasks(project_id,title,description,status,priority,assignee,due_date,tags,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                        (pid, title, desc, status, pri, assignee, due, json.dumps(tags), now()))
        tids.append(cur.lastrowid)
    c.execute("INSERT INTO subtasks(task_id,title,done) VALUES(?,?,?)", (tids[1], "Create project page template", 1))
    c.execute("INSERT INTO subtasks(task_id,title,done) VALUES(?,?,?)", (tids[1], "Add screenshots", 0))
    c.execute("INSERT INTO comments(task_id,author,body,created_at) VALUES(?,?,?,?)", (tids[1], "Shakhar", "Homepage design is approved, reuse its style.", now()))
    c.execute("INSERT INTO goals(workspace_id,title,target,progress,due_date,created_at) VALUES(?,?,?,?,?,?)", (ws, "Ship 50 public projects", 50, 9, "2026-12-31", now()))
    c.execute("INSERT INTO goals(workspace_id,title,target,progress,due_date,created_at) VALUES(?,?,?,?,?,?)", (ws, "Land a Python job", 1, 0, "2027-01-31", now()))
print("Seeded: 1 workspace, 3 projects, 15 tasks, 2 goals.")
