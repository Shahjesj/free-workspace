# Free Workspace — a free Notion-style workspace

**Free Workspace** is a free, local alternative to Notion Plus (~$10/user/month).
Write pages, organise tasks on a kanban board, keep data in tables, search
everything, and export pages as Markdown or PDF — no account, no subscription,
no data leaving your computer.

> Not affiliated with, endorsed by, or connected to Notion Labs, Inc.
> This is original code with an original interface, inspired by the *idea* of
> a block-based workspace — no Notion code, branding, or assets are used.

![Free Workspace UI](docs/screenshot.png)

## Features

- **Pages + nested pages** — an unlimited tree of pages with icons and tags.
- **Block editor** — headings (H1–H3), text, to-do checkboxes, bullets,
  numbered lists, quotes, code blocks, and dividers. Click any block to edit.
- **Search** — full-text search across page titles, tags, block content, and
  task titles.
- **Templates** — Meeting Notes, Project Plan, Daily Journal, Reading List.
- **Tasks + kanban board** — to-do / in-progress / done columns, priority,
  due dates, move tasks with one click.
- **Databases / tables** — create a table with custom columns, add rows,
  view it as a clean table.
- **Export** — any page as Markdown (`.md`) or PDF.
- **Local-first** — SQLite database (`workspace.db`), runs on your machine.

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py        # optional: load the sample workspace
./run.sh                        # or: .venv/bin/python -m uvicorn app.main:app --port 8000
```

Then open http://127.0.0.1:8000

## Sample workspace

`seed.py` creates a ready-made workspace so you can see everything at once:

- **6 pages** — Welcome, Launch Plan, Meeting Notes, Daily Journal,
  Code Snippets, plus a nested "Python tips" page
- **27 blocks** — headings, todos, bullets, quotes, a code block
- **6 tasks** on the Launch kanban board (2 done, 2 in progress, 2 to do)
- **1 database table** — Project Tracker with 3 rows

## API

| Endpoint | What it does |
|---|---|
| `GET /api/pages` | List pages (filter `?parent_id=`) |
| `POST /api/pages` | Create a page |
| `GET /api/pages/{id}` | Page + its blocks + children |
| `POST /api/pages/{id}/blocks` | Add a block |
| `PUT /api/blocks/{id}` | Edit / tick a block |
| `GET /api/kanban` | Tasks grouped by status |
| `POST /api/tasks` | Create a task |
| `POST /api/tables` + `POST /api/tables/{id}/rows` | Databases |
| `GET /api/search?q=` | Search pages, blocks, tasks |
| `GET /api/templates` | List templates |
| `GET /api/pages/{id}/export?format=markdown\|pdf` | Export a page |

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
# 15 tests, all passing
```

## Honest limitations

- Single-user, single workspace — no accounts, sharing, or real-time
  collaboration (that's what Notion's paid plans sell).
- No offline sync / mobile app; the web UI is the app.
- PDF export is a simple styled document, not a pixel-perfect print layout.
- Search is substring search over SQLite, not a full-text index.
