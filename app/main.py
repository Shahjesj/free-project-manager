"""Free Project Manager — a free, local ClickUp-style workspace.
Original code, no affiliation with ClickUp. FastAPI + SQLite, no account, no cloud.
"""
import os, sqlite3, json
from datetime import datetime, date
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from typing import Optional

DB_PATH = os.environ.get("FREE_PM_DB", os.path.join(os.path.dirname(os.path.dirname(__file__)), "data.db"))
STATUSES = ["Todo", "In Progress", "Review", "Done"]
PRIORITIES = ["Low", "Medium", "High", "Urgent"]

def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def init_db():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS workspaces(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, created_at TEXT);
        CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY AUTOINCREMENT, workspace_id INTEGER NOT NULL REFERENCES workspaces(id), name TEXT NOT NULL, description TEXT DEFAULT '', color TEXT DEFAULT '#7c5cff', created_at TEXT);
        CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL REFERENCES projects(id), title TEXT NOT NULL, description TEXT DEFAULT '', status TEXT DEFAULT 'Todo', priority TEXT DEFAULT 'Medium', assignee TEXT DEFAULT '', due_date TEXT DEFAULT '', tags TEXT DEFAULT '[]', created_at TEXT);
        CREATE TABLE IF NOT EXISTS subtasks(id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER NOT NULL REFERENCES tasks(id), title TEXT NOT NULL, done INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER NOT NULL REFERENCES tasks(id), author TEXT DEFAULT 'You', body TEXT NOT NULL, created_at TEXT);
        CREATE TABLE IF NOT EXISTS time_entries(id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER NOT NULL REFERENCES tasks(id), started_at TEXT NOT NULL, ended_at TEXT, minutes INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS goals(id INTEGER PRIMARY KEY AUTOINCREMENT, workspace_id INTEGER NOT NULL REFERENCES workspaces(id), title TEXT NOT NULL, target INTEGER NOT NULL, progress INTEGER DEFAULT 0, due_date TEXT DEFAULT '', created_at TEXT);
        """)

def rowdict(r):
    d = dict(r)
    if "tags" in d:
        try: d["tags"] = json.loads(d["tags"])
        except Exception: d["tags"] = []
    return d

init_db()
app = FastAPI(title="Free Project Manager")

# ---------- models ----------
class WorkspaceIn(BaseModel):
    name: str
class ProjectIn(BaseModel):
    workspace_id: int
    name: str
    description: str = ""
    color: str = "#7c5cff"
class TaskIn(BaseModel):
    project_id: int
    title: str
    description: str = ""
    status: str = "Todo"
    priority: str = "Medium"
    assignee: str = ""
    due_date: str = ""
    tags: list = []
class TaskPatch(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee: Optional[str] = None
    due_date: Optional[str] = None
    tags: Optional[list] = None
class SubtaskIn(BaseModel):
    title: str
class CommentIn(BaseModel):
    author: str = "You"
    body: str
class GoalIn(BaseModel):
    workspace_id: int
    title: str
    target: int
    progress: int = 0
    due_date: str = ""

def now():
    return datetime.now().isoformat(timespec="seconds")

# ---------- helpers ----------
def task_with_extras(t):
    d = rowdict(t)
    with conn() as c:
        d["subtasks"] = [dict(r) for r in c.execute("SELECT * FROM subtasks WHERE task_id=?", (d["id"],))]
        d["comments"] = [dict(r) for r in c.execute("SELECT * FROM comments WHERE task_id=?", (d["id"],))]
        mins = c.execute("SELECT COALESCE(SUM(minutes),0) FROM time_entries WHERE task_id=?", (d["id"],)).fetchone()[0]
        d["minutes_logged"] = mins
        d["timer_running"] = c.execute("SELECT COUNT(*) FROM time_entries WHERE task_id=? AND ended_at IS NULL", (d["id"],)).fetchone()[0] > 0
    return d

# ---------- api ----------
@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/workspaces")
def list_workspaces():
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM workspaces ORDER BY id")]

@app.post("/api/workspaces", status_code=201)
def create_workspace(w: WorkspaceIn):
    with conn() as c:
        cur = c.execute("INSERT INTO workspaces(name,created_at) VALUES(?,?)", (w.name, now()))
        return {"id": cur.lastrowid, "name": w.name}

@app.get("/api/projects")
def list_projects(workspace_id: Optional[int] = None):
    with conn() as c:
        if workspace_id:
            rows = c.execute("SELECT * FROM projects WHERE workspace_id=? ORDER BY id", (workspace_id,))
        else:
            rows = c.execute("SELECT * FROM projects ORDER BY id")
        return [dict(r) for r in rows]

@app.post("/api/projects", status_code=201)
def create_project(p: ProjectIn):
    with conn() as c:
        if not c.execute("SELECT 1 FROM workspaces WHERE id=?", (p.workspace_id,)).fetchone():
            raise HTTPException(404, "workspace not found")
        cur = c.execute("INSERT INTO projects(workspace_id,name,description,color,created_at) VALUES(?,?,?,?,?)",
                        (p.workspace_id, p.name, p.description, p.color, now()))
        return {"id": cur.lastrowid, "workspace_id": p.workspace_id, "name": p.name}

@app.get("/api/tasks")
def list_tasks(project_id: Optional[int] = None, status: Optional[str] = None, assignee: Optional[str] = None):
    q = "SELECT * FROM tasks WHERE 1=1"
    args = []
    if project_id: q += " AND project_id=?"; args.append(project_id)
    if status: q += " AND status=?"; args.append(status)
    if assignee: q += " AND assignee LIKE ?"; args.append(f"%{assignee}%")
    q += " ORDER BY id"
    with conn() as c:
        return [task_with_extras(r) for r in c.execute(q, args)]

@app.post("/api/tasks", status_code=201)
def create_task(t: TaskIn):
    if t.status not in STATUSES: raise HTTPException(400, f"status must be one of {STATUSES}")
    if t.priority not in PRIORITIES: raise HTTPException(400, f"priority must be one of {PRIORITIES}")
    with conn() as c:
        if not c.execute("SELECT 1 FROM projects WHERE id=?", (t.project_id,)).fetchone():
            raise HTTPException(404, "project not found")
        cur = c.execute("INSERT INTO tasks(project_id,title,description,status,priority,assignee,due_date,tags,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                        (t.project_id, t.title, t.description, t.status, t.priority, t.assignee, t.due_date, json.dumps(t.tags), now()))
        return task_with_extras(c.execute("SELECT * FROM tasks WHERE id=?", (cur.lastrowid,)).fetchone())

@app.patch("/api/tasks/{task_id}")
def patch_task(task_id: int, p: TaskPatch):
    with conn() as c:
        row = c.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not row: raise HTTPException(404, "task not found")
        d = rowdict(row)
        for k, v in p.model_dump(exclude_unset=True).items():
            if k == "status" and v not in STATUSES: raise HTTPException(400, "bad status")
            if k == "priority" and v not in PRIORITIES: raise HTTPException(400, "bad priority")
            d[k] = v
        c.execute("UPDATE tasks SET title=?,description=?,status=?,priority=?,assignee=?,due_date=?,tags=? WHERE id=?",
                  (d["title"], d["description"], d["status"], d["priority"], d["assignee"], d["due_date"], json.dumps(d["tags"]), task_id))
        return task_with_extras(c.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())

@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int):
    with conn() as c:
        if not c.execute("SELECT 1 FROM tasks WHERE id=?", (task_id,)).fetchone():
            raise HTTPException(404, "task not found")
        c.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        return {"deleted": task_id}

@app.post("/api/tasks/{task_id}/subtasks", status_code=201)
def add_subtask(task_id: int, s: SubtaskIn):
    with conn() as c:
        if not c.execute("SELECT 1 FROM tasks WHERE id=?", (task_id,)).fetchone(): raise HTTPException(404, "task not found")
        cur = c.execute("INSERT INTO subtasks(task_id,title) VALUES(?,?)", (task_id, s.title))
        return {"id": cur.lastrowid, "task_id": task_id, "title": s.title, "done": 0}

@app.patch("/api/subtasks/{sub_id}")
def toggle_subtask(sub_id: int, done: bool = True):
    with conn() as c:
        if not c.execute("SELECT 1 FROM subtasks WHERE id=?", (sub_id,)).fetchone(): raise HTTPException(404, "subtask not found")
        c.execute("UPDATE subtasks SET done=? WHERE id=?", (1 if done else 0, sub_id))
        return {"id": sub_id, "done": done}

@app.post("/api/tasks/{task_id}/comments", status_code=201)
def add_comment(task_id: int, cm: CommentIn):
    with conn() as c:
        if not c.execute("SELECT 1 FROM tasks WHERE id=?", (task_id,)).fetchone(): raise HTTPException(404, "task not found")
        cur = c.execute("INSERT INTO comments(task_id,author,body,created_at) VALUES(?,?,?,?)", (task_id, cm.author, cm.body, now()))
        return {"id": cur.lastrowid, "task_id": task_id, "author": cm.author, "body": cm.body}

@app.post("/api/tasks/{task_id}/timer/start")
def timer_start(task_id: int):
    with conn() as c:
        if not c.execute("SELECT 1 FROM tasks WHERE id=?", (task_id,)).fetchone(): raise HTTPException(404, "task not found")
        if c.execute("SELECT 1 FROM time_entries WHERE task_id=? AND ended_at IS NULL", (task_id,)).fetchone():
            raise HTTPException(409, "timer already running")
        cur = c.execute("INSERT INTO time_entries(task_id,started_at) VALUES(?,?)", (task_id, now()))
        return {"id": cur.lastrowid, "task_id": task_id, "started_at": now()}

@app.post("/api/tasks/{task_id}/timer/stop")
def timer_stop(task_id: int):
    with conn() as c:
        row = c.execute("SELECT * FROM time_entries WHERE task_id=? AND ended_at IS NULL ORDER BY id DESC LIMIT 1", (task_id,)).fetchone()
        if not row: raise HTTPException(409, "no timer running")
        start = datetime.fromisoformat(row["started_at"])
        mins = max(1, int((datetime.now() - start).total_seconds() // 60)) if (datetime.now() - start).total_seconds() >= 60 else 0
        # For short test runs, count at least 1 minute only if >=60s elapsed; otherwise 0 but still close it.
        c.execute("UPDATE time_entries SET ended_at=?, minutes=? WHERE id=?", (now(), mins, row["id"]))
        return {"id": row["id"], "minutes": mins}

@app.get("/api/goals")
def list_goals(workspace_id: Optional[int] = None):
    with conn() as c:
        rows = c.execute("SELECT * FROM goals WHERE workspace_id=? ORDER BY id", (workspace_id,)) if workspace_id else c.execute("SELECT * FROM goals ORDER BY id")
        return [dict(r) for r in rows]

@app.post("/api/goals", status_code=201)
def create_goal(g: GoalIn):
    with conn() as c:
        cur = c.execute("INSERT INTO goals(workspace_id,title,target,progress,due_date,created_at) VALUES(?,?,?,?,?,?)",
                        (g.workspace_id, g.title, g.target, g.progress, g.due_date, now()))
        return {"id": cur.lastrowid, "title": g.title, "target": g.target, "progress": g.progress}

@app.patch("/api/goals/{goal_id}")
def patch_goal(goal_id: int, progress: int):
    with conn() as c:
        if not c.execute("SELECT 1 FROM goals WHERE id=?", (goal_id,)).fetchone(): raise HTTPException(404, "goal not found")
        c.execute("UPDATE goals SET progress=? WHERE id=?", (progress, goal_id))
        return {"id": goal_id, "progress": progress}

@app.get("/api/dashboard")
def dashboard(workspace_id: Optional[int] = None):
    with conn() as c:
        projects = c.execute("SELECT id FROM projects" + (" WHERE workspace_id=?" if workspace_id else ""), ([workspace_id] if workspace_id else [])).fetchall()
        pids = [r["id"] for r in projects]
        if not pids:
            return {"total_tasks": 0, "by_status": {s: 0 for s in STATUSES}, "overdue": 0, "workload": {}, "total_minutes": 0}
        ph = ",".join("?" * len(pids))
        tasks = c.execute(f"SELECT * FROM tasks WHERE project_id IN ({ph})", pids).fetchall()
        by_status = {s: 0 for s in STATUSES}
        workload = {}
        overdue = 0
        today = date.today().isoformat()
        for t in tasks:
            by_status[t["status"]] = by_status.get(t["status"], 0) + 1
            if t["assignee"]:
                workload[t["assignee"]] = workload.get(t["assignee"], 0) + 1
            if t["due_date"] and t["due_date"] < today and t["status"] != "Done":
                overdue += 1
        mins = c.execute(f"SELECT COALESCE(SUM(minutes),0) FROM time_entries WHERE task_id IN (SELECT id FROM tasks WHERE project_id IN ({ph}))", pids).fetchone()[0]
        return {"total_tasks": len(tasks), "by_status": by_status, "overdue": overdue, "workload": workload, "total_minutes": mins}

# ---------- UI ----------
@app.get("/", response_class=HTMLResponse)
def home():
    return HTML_PAGE

HTML_PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Free Project Manager</title>
<style>
body{margin:0;font-family:system-ui,Arial;background:#0f1220;color:#eef0ff}
header{background:#171a2e;padding:14px 22px;display:flex;justify-content:space-between;align-items:center}
header b{font-size:20px}.pill{background:#7c5cff;color:#fff;padding:4px 10px;border-radius:20px;font-size:12px}
main{display:flex;min-height:calc(100vh - 60px)}
aside{width:230px;background:#171a2e;padding:16px}
aside h3{color:#9aa3c7;font-size:12px;text-transform:uppercase;letter-spacing:1px}
aside .proj{padding:8px 10px;border-radius:8px;margin:4px 0;background:#232744;cursor:pointer}
aside .proj.active{outline:2px solid #7c5cff}
section{flex:1;padding:20px}
.cards{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin-bottom:18px}
.card{background:#1c2036;padding:14px;border-radius:12px}.card b{font-size:26px;display:block}
.card span{color:#9aa3c7;font-size:13px}
.tabs button{background:#232744;color:#fff;border:0;padding:8px 14px;border-radius:8px;margin-right:6px;cursor:pointer}
.tabs button.active{background:#7c5cff}
.kanban{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:14px}
.col{background:#1c2036;border-radius:12px;padding:10px;min-height:200px}
.col h4{margin:4px 0 10px}
.task{background:#232744;border-radius:10px;padding:10px;margin-bottom:8px}
.task .t{font-weight:700}.task .m{color:#9aa3c7;font-size:12px;margin-top:4px}
.tag{display:inline-block;background:#7c5cff33;color:#b9a8ff;border-radius:6px;padding:1px 6px;font-size:11px;margin-right:4px}
.pri-High{color:#ff7b7b}.pri-Urgent{color:#ff5252;font-weight:700}.pri-Medium{color:#ffd166}.pri-Low{color:#8be0a4}
input,select,textarea{background:#232744;color:#fff;border:1px solid #33395c;border-radius:8px;padding:8px;margin:4px 4px 4px 0}
button{background:#7c5cff;color:#fff;border:0;padding:9px 14px;border-radius:8px;cursor:pointer}
table{width:100%;border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid #2a2f4d;text-align:left;font-size:14px}
.view{display:none}.view.active{display:block}
</style></head><body>
<header><b>⬢ Free Project Manager</b><span class="pill">FREE FOREVER · NO ACCOUNT · LOCAL</span></header>
<main><aside><h3>Workspace</h3><div id="ws"></div><h3>Projects</h3><div id="projects"></div>
<h3>New task</h3><input id="nt" placeholder="Task title" style="width:92%"><br>
<select id="np"><option value="Low">Low</option><option value="Medium" selected>Medium</option><option value="High">High</option><option value="Urgent">Urgent</option></select>
<input id="na" placeholder="Assignee"><input id="nd" type="date"><br><button onclick="addTask()">+ Add task</button>
</aside>
<section>
<div class="cards" id="stats"></div>
<div class="tabs"><button class="active" onclick="show('kanban',this)">Kanban</button><button onclick="show('list',this)">List</button><button onclick="show('cal',this)">Calendar</button><button onclick="show('goals',this)">Goals</button></div>
<div id="kanban" class="view active"><div class="kanban" id="board"></div></div>
<div id="list" class="view"><table><thead><tr><th>Task</th><th>Status</th><th>Priority</th><th>Assignee</th><th>Due</th><th>Time</th></tr></thead><tbody id="rows"></tbody></table></div>
<div id="cal" class="view"><div id="calview"></div></div>
<div id="goals" class="view"><div id="goalview"></div></div>
<p style="color:#9aa3c7;font-size:13px">Free Project Manager — free alternative to ClickUp. Not affiliated with ClickUp. Your data stays on this computer.</p>
</section></main>
<script>
let curProj=null, allTasks=[];
function show(id,btn){document.querySelectorAll('.view').forEach(v=>v.classList.remove('active'));document.getElementById(id).classList.add('active');document.querySelectorAll('.tabs button').forEach(b=>b.classList.remove('active'));btn.classList.add('active');}
async function j(u,o){const r=await fetch(u,o);return r.json();}
async function load(){
 const ws=await j('/api/workspaces'); document.getElementById('ws').innerHTML=ws.map(w=>`<div>${w.name}</div>`).join('')||'No workspace yet';
 const ps=await j('/api/projects'); document.getElementById('projects').innerHTML=ps.map(p=>`<div class="proj ${p.id===curProj?'active':''}" onclick="curProj=${p.id};load()">${p.name}</div>`).join('');
 if(!curProj&&ps.length)curProj=ps[0].id;
 allTasks=await j('/api/tasks'+(curProj?`?project_id=${curProj}`:''));
 const d=await j('/api/dashboard');
 document.getElementById('stats').innerHTML=`<div class="card"><b>${d.total_tasks}</b><span>Total tasks</span></div><div class="card"><b>${d.by_status['Todo']||0}</b><span>To do</span></div><div class="card"><b>${d.by_status['In Progress']||0}</b><span>In progress</span></div><div class="card"><b>${d.by_status['Done']||0}</b><span>Done</span></div><div class="card"><b>${d.overdue}</b><span>Overdue</span></div>`;
 const cols=['Todo','In Progress','Review','Done'];
 document.getElementById('board').innerHTML=cols.map(c=>`<div class="col"><h4>${c} (${allTasks.filter(t=>t.status===c).length})</h4>`+allTasks.filter(t=>t.status===c).map(t=>`<div class="task"><div class="t">${t.title}</div><div class="m"><span class="pri-${t.priority}">${t.priority}</span> · ${t.assignee||'Unassigned'} · ${t.due_date||'no due date'}</div><div>${(t.tags||[]).map(x=>`<span class="tag">${x}</span>`).join('')}</div><div class="m">⏱ ${t.minutes_logged} min · ${t.subtasks.filter(s=>s.done).length}/${t.subtasks.length} subtasks · 💬 ${t.comments.length}</div><button onclick="moveTask(${t.id},'${next(c)}')">Move →</button> <button onclick="timer(${t.id})">⏱ Start/Stop</button></div>`).join('')+'</div>').join('');
 document.getElementById('rows').innerHTML=allTasks.map(t=>`<tr><td>${t.title}</td><td>${t.status}</td><td>${t.priority}</td><td>${t.assignee||'-'}</td><td>${t.due_date||'-'}</td><td>${t.minutes_logged} min</td></tr>`).join('');
 const byDate={}; allTasks.forEach(t=>{if(t.due_date){(byDate[t.due_date]=byDate[t.due_date]||[]).push(t.title);}});
 document.getElementById('calview').innerHTML=Object.keys(byDate).sort().map(dt=>`<p><b>${dt}</b> — ${byDate[dt].join(', ')}</p>`).join('')||'No due dates yet.';
 const gs=await j('/api/goals'); document.getElementById('goalview').innerHTML=gs.map(g=>`<p><b>${g.title}</b> — ${g.progress}/${g.target} (${Math.round(100*g.progress/Math.max(1,g.target))}%)</p>`).join('')||'No goals yet.';
}
function next(c){return {'Todo':'In Progress','In Progress':'Review','Review':'Done','Done':'Todo'}[c];}
async function moveTask(id,s){await j('/api/tasks/'+id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({status:s})});load();}
async function timer(id){const t=allTasks.find(x=>x.id===id); if(t&&t.timer_running){await j('/api/tasks/'+id+'/timer/stop',{method:'POST'});}else{await j('/api/tasks/'+id+'/timer/start',{method:'POST'});} load();}
async function addTask(){const title=document.getElementById('nt').value; if(!title||!curProj)return alert('Enter a title'); await j('/api/tasks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project_id:curProj,title,priority:document.getElementById('np').value,assignee:document.getElementById('na').value,due_date:document.getElementById('nd').value})}); document.getElementById('nt').value=''; load();}
load();
</script></body></html>
"""
