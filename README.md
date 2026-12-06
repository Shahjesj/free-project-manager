# Free Project Manager

A free, local alternative to ClickUp (~$9/user/month) — workspaces, projects, tasks, kanban, time tracking, goals, and a dashboard. No account, no cloud, no subscription. Your data stays on your computer.

**Not affiliated with ClickUp.** Original code, original UI.

![Kanban + dashboard](docs/screenshot-kanban.png)

## Features

- **Workspaces & projects** — create workspaces, then projects inside them (with colours)
- **Tasks** — title, description, status (Todo / In Progress / Review / Done), priority (Low / Medium / High / Urgent), assignee, due date, tags
- **Kanban board** — drag-free move buttons, one column per status, per project
- **List view** — every task in a sortable table
- **Calendar view** — tasks grouped by due date
- **Subtasks & comments** — checklists and discussion on every task
- **Time tracking** — start/stop timer per task, total minutes logged, double-start rejected
- **Goals / milestones** — target + progress, with percentage
- **Dashboard** — total tasks, tasks by status, overdue count, workload per assignee, total time logged
- **REST API + web UI** — same engine behind both

## Seed data (real, end-to-end)

`python seed.py` creates 1 workspace, 3 projects, 15 tasks, 2 goals:

| | Count |
|---|---|
| Total tasks | 15 |
| Todo | 7 |
| In Progress | 3 |
| Review | 2 |
| Done | 3 |
| Overdue | 0 |

Projects: Website Redesign, Job Hunt 2026, Voice Studio Launch. Goals: "Ship 50 public projects" (9/50), "Land a Python job" (0/1).

## Install & run

```bash
./run.sh            # creates venv, installs deps, seeds, serves http://127.0.0.1:8000
# or manually:
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py
.venv/bin/uvicorn app.main:app --port 8000
```

## API (examples)

```bash
curl http://127.0.0.1:8000/api/dashboard
curl http://127.0.0.1:8000/api/tasks?project_id=1
curl -X POST http://127.0.0.1:8000/api/tasks -H 'Content-Type: application/json' \
  -d '{"project_id":1,"title":"Ship it","priority":"High","assignee":"Shakhar"}'
curl -X PATCH http://127.0.0.1:8000/api/tasks/1 -H 'Content-Type: application/json' \
  -d '{"status":"Done"}'
curl -X POST http://127.0.0.1:8000/api/tasks/1/timer/start
curl -X POST http://127.0.0.1:8000/api/tasks/1/timer/stop
```

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
# 11 passed
```

## Honest limitations

- Single user, local SQLite only — no multi-user accounts, no real-time collaboration
- No Google/Outlook calendar sync, no email notifications, no file attachments
- Time tracking rounds to whole minutes; the timer is per task, not per user
- No drag-and-drop on the kanban (move buttons instead) — keeps it dependency-free
