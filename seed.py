"""Seed a sample workspace: 5 pages, 1 kanban with 6 tasks, 1 table. Run: python seed.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("FREE_WORKSPACE_DB", "sqlite:///./workspace.db")

from app.database import Block, DataTable, Page, TableRow, Task, get_session, init_db
from datetime import datetime

init_db()
s = get_session()
# clean slate for the demo
for m in (Block, TableRow, Task, DataTable, Page):
    s.query(m).delete()
s.commit()

now = datetime.utcnow()


def page(title, icon, tags=""):
    p = Page(title=title, icon=icon, tags=tags, created_at=now, updated_at=now)
    s.add(p)
    s.flush()
    return p


def block(pid, btype, content, pos, checked=False, lang=""):
    s.add(Block(page_id=pid, type=btype, content=content, position=pos, checked=checked, language=lang))


home = page("Welcome to Free Workspace", "🏠", "welcome,guide")
block(home.id, "h1", "Welcome to Free Workspace", 0)
block(home.id, "text", "Your notes, tasks and tables — free, local, no account needed.", 1)
block(home.id, "h2", "What you can do here", 2)
block(home.id, "todo", "Create a page from a template", 3, checked=True)
block(home.id, "todo", "Move a task across the kanban board", 4)
block(home.id, "todo", "Export a page as Markdown or PDF", 5)

plan = page("Launch Plan", "🚀", "project,launch")
block(plan.id, "h1", "Launch Plan", 0)
block(plan.id, "text", "Goal: launch the portfolio site by end of December.", 1)
block(plan.id, "h2", "Milestones", 2)
block(plan.id, "todo", "Finish homepage design", 3, checked=True)
block(plan.id, "todo", "Write case studies", 4)
block(plan.id, "bullet", "Ask a friend to review the copy", 5)

notes = page("Meeting Notes — Team Sync", "📝", "meeting")
block(notes.id, "h1", "Meeting Notes — Team Sync", 0)
block(notes.id, "text", "Date: 6 Dec 2026 · Attendees: Shakhar, Priya, Arjun", 1)
block(notes.id, "h2", "Decisions", 2)
block(notes.id, "bullet", "Ship the free workspace app this week", 3)
block(notes.id, "quote", "Simple beats fancy when the deadline is real.", 4)

journal = page("Daily Journal", "📓", "journal,daily")
block(journal.id, "h1", "Daily Journal", 0)
block(journal.id, "text", "Today I built a whole workspace app from scratch.", 1)
block(journal.id, "h2", "Tomorrow's top 3", 2)
block(journal.id, "todo", "Record a demo video", 3)
block(journal.id, "todo", "Push all 6 projects to GitHub", 4)

code = page("Code Snippets", "💻", "code,python")
block(code.id, "h1", "Code Snippets", 0)
block(code.id, "code", "def hello():\n    return 'Hello, Free Workspace!'", 1, lang="python")
block(code.id, "text", "Keep useful snippets here so you never lose them.", 2)
# nested page under Code Snippets
child = Page(title="Python tips", icon="🐍", parent_id=code.id, tags="python", created_at=now, updated_at=now)
s.add(child)
s.flush()
block(child.id, "h1", "Python tips", 0)
block(child.id, "bullet", "Use list comprehensions for short transforms", 1)

tasks = [
    ("Design the homepage", "todo", "high", "2026-12-08"),
    ("Write the README", "todo", "medium", "2026-12-09"),
    ("Build the kanban board", "in_progress", "high", "2026-12-07"),
    ("Test the export feature", "in_progress", "medium", "2026-12-08"),
    ("Record a demo video", "done", "low", "2026-12-06"),
    ("Push to GitHub", "done", "medium", "2026-12-06"),
]
for title, status, prio, due in tasks:
    s.add(Task(title=title, status=status, priority=prio, due_date=due, board="Launch", created_at=now))

table = DataTable(name="Project Tracker", page_id=plan.id, columns="Name,Status,Owner")
s.add(table)
s.flush()
for row in [
    {"Name": "Homepage", "Status": "In progress", "Owner": "Shakhar"},
    {"Name": "README", "Status": "Todo", "Owner": "Shakhar"},
    {"Name": "Demo video", "Status": "Done", "Owner": "Priya"},
]:
    import json
    s.add(TableRow(table_id=table.id, data=json.dumps(row)))

s.commit()
print(f"Seeded: {s.query(Page).count()} pages, {s.query(Block).count()} blocks, "
      f"{s.query(Task).count()} tasks, {s.query(DataTable).count()} table(s)")
s.close()
