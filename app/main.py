"""Free Workspace API — pages, blocks, tasks/kanban, tables, search, templates, export."""
import io
import json
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import or_

from app.database import Block, DataTable, Page, TableRow, Task, get_session, init_db

app = FastAPI(title="Free Workspace", version="1.0.0")
init_db()

BLOCK_TYPES = {"h1", "h2", "h3", "text", "todo", "bullet", "numbered",
               "quote", "code", "divider", "table"}
TASK_STATUSES = {"todo", "in_progress", "done"}

TEMPLATES = {
    "meeting-notes": {
        "title": "Meeting Notes", "icon": "🤝",
        "blocks": [
            ("h1", "Meeting Notes", ""),
            ("text", "Date: ________   Attendees: ________", ""),
            ("h2", "Agenda", ""),
            ("bullet", "Item 1", ""),
            ("bullet", "Item 2", ""),
            ("h2", "Decisions", ""),
            ("todo", "Follow up on decision 1", ""),
            ("h2", "Action items", ""),
            ("todo", "Owner to do this by Friday", ""),
        ],
    },
    "project-plan": {
        "title": "Project Plan", "icon": "🚀",
        "blocks": [
            ("h1", "Project Plan", ""),
            ("text", "Goal: describe what success looks like.", ""),
            ("h2", "Milestones", ""),
            ("todo", "Milestone 1 — research", ""),
            ("todo", "Milestone 2 — build", ""),
            ("todo", "Milestone 3 — launch", ""),
            ("h2", "Risks", ""),
            ("bullet", "Risk 1 and how we handle it", ""),
            ("h2", "Timeline", ""),
            ("table", "Phase | Owner | Due\nResearch | Team | Week 1\nBuild | Team | Week 3", ""),
        ],
    },
    "daily-journal": {
        "title": "Daily Journal", "icon": "📓",
        "blocks": [
            ("h1", "Daily Journal", ""),
            ("text", "Today I am grateful for…", ""),
            ("h2", "What went well", ""),
            ("bullet", "", ""),
            ("h2", "What to improve", ""),
            ("bullet", "", ""),
            ("h2", "Tomorrow's top 3", ""),
            ("todo", "", ""),
            ("todo", "", ""),
            ("todo", "", ""),
        ],
    },
    "reading-list": {
        "title": "Reading List", "icon": "📚",
        "blocks": [
            ("h1", "Reading List", ""),
            ("todo", "Book 1 — Author", ""),
            ("todo", "Book 2 — Author", ""),
            ("h2", "Notes", ""),
            ("quote", "A quote worth remembering.", ""),
        ],
    },
}


def now():
    return datetime.utcnow()


# ---------- schemas ----------
class PageIn(BaseModel):
    title: str = "Untitled"
    icon: str = "📄"
    parent_id: int | None = None
    tags: str = ""


class PageUpdate(BaseModel):
    title: str | None = None
    icon: str | None = None
    tags: str | None = None
    parent_id: int | None = None


class BlockIn(BaseModel):
    type: str = "text"
    content: str = ""
    checked: bool = False
    language: str = ""
    position: int | None = None


class BlockUpdate(BaseModel):
    type: str | None = None
    content: str | None = None
    checked: bool | None = None
    language: str | None = None
    position: int | None = None


class TaskIn(BaseModel):
    title: str
    status: str = "todo"
    priority: str = "medium"
    due_date: str = ""
    board: str = "General"
    page_id: int | None = None


class TaskUpdate(BaseModel):
    title: str | None = None
    status: str | None = None
    priority: str | None = None
    due_date: str | None = None
    board: str | None = None


class TableIn(BaseModel):
    name: str
    page_id: int | None = None
    columns: str = "Name,Status,Owner"


class RowIn(BaseModel):
    data: dict = {}


def page_dict(p):
    return {"id": p.id, "title": p.title, "icon": p.icon, "parent_id": p.parent_id,
            "tags": p.tags, "created_at": str(p.created_at), "updated_at": str(p.updated_at)}


def block_dict(b):
    return {"id": b.id, "page_id": b.page_id, "type": b.type, "content": b.content,
            "checked": b.checked, "language": b.language, "position": b.position}


def task_dict(t):
    return {"id": t.id, "title": t.title, "status": t.status, "priority": t.priority,
            "due_date": t.due_date, "board": t.board, "page_id": t.page_id}


def table_dict(t):
    return {"id": t.id, "name": t.name, "page_id": t.page_id,
            "columns": t.columns.split(",") if t.columns else [],
            "rows": [{"id": r.id, "data": json.loads(r.data)} for r in t.rows]}


# ---------- pages ----------
@app.get("/api/pages")
def list_pages(parent_id: int | None = None):
    s = get_session()
    q = s.query(Page)
    if parent_id is not None:
        q = q.filter(Page.parent_id == parent_id)
    pages = q.order_by(Page.updated_at.desc().nullslast(), Page.id.desc()).all()
    out = [page_dict(p) for p in pages]
    s.close()
    return out


@app.post("/api/pages", status_code=201)
def create_page(body: PageIn):
    s = get_session()
    if body.parent_id is not None and not s.get(Page, body.parent_id):
        s.close()
        raise HTTPException(404, "Parent page not found")
    p = Page(title=body.title or "Untitled", icon=body.icon,
             parent_id=body.parent_id, tags=body.tags, created_at=now(), updated_at=now())
    s.add(p)
    s.commit()
    s.refresh(p)
    out = page_dict(p)
    s.close()
    return out


@app.get("/api/pages/{page_id}")
def get_page(page_id: int):
    s = get_session()
    p = s.get(Page, page_id)
    if not p:
        s.close()
        raise HTTPException(404, "Page not found")
    blocks = s.query(Block).filter(Block.page_id == page_id).order_by(Block.position, Block.id).all()
    children = s.query(Page).filter(Page.parent_id == page_id).all()
    out = page_dict(p)
    out["blocks"] = [block_dict(b) for b in blocks]
    out["children"] = [page_dict(c) for c in children]
    s.close()
    return out


@app.put("/api/pages/{page_id}")
def update_page(page_id: int, body: PageUpdate):
    s = get_session()
    p = s.get(Page, page_id)
    if not p:
        s.close()
        raise HTTPException(404, "Page not found")
    if body.title is not None:
        p.title = body.title
    if body.icon is not None:
        p.icon = body.icon
    if body.tags is not None:
        p.tags = body.tags
    if body.parent_id is not None:
        p.parent_id = body.parent_id
    p.updated_at = now()
    s.commit()
    out = page_dict(p)
    s.close()
    return out


@app.delete("/api/pages/{page_id}")
def delete_page(page_id: int):
    s = get_session()
    p = s.get(Page, page_id)
    if not p:
        s.close()
        raise HTTPException(404, "Page not found")
    s.delete(p)
    s.commit()
    s.close()
    return {"deleted": page_id}


# ---------- blocks ----------
@app.post("/api/pages/{page_id}/blocks", status_code=201)
def add_block(page_id: int, body: BlockIn):
    if body.type not in BLOCK_TYPES:
        raise HTTPException(400, f"Unknown block type: {body.type}")
    s = get_session()
    if not s.get(Page, page_id):
        s.close()
        raise HTTPException(404, "Page not found")
    pos = body.position
    if pos is None:
        last = s.query(Block).filter(Block.page_id == page_id).order_by(Block.position.desc()).first()
        pos = (last.position + 1) if last else 0
    b = Block(page_id=page_id, type=body.type, content=body.content,
              checked=body.checked, language=body.language, position=pos)
    s.add(b)
    s.commit()
    s.refresh(b)
    out = block_dict(b)
    s.close()
    return out


@app.put("/api/blocks/{block_id}")
def update_block(block_id: int, body: BlockUpdate):
    s = get_session()
    b = s.get(Block, block_id)
    if not b:
        s.close()
        raise HTTPException(404, "Block not found")
    if body.type is not None:
        if body.type not in BLOCK_TYPES:
            s.close()
            raise HTTPException(400, f"Unknown block type: {body.type}")
        b.type = body.type
    if body.content is not None:
        b.content = body.content
    if body.checked is not None:
        b.checked = body.checked
    if body.language is not None:
        b.language = body.language
    if body.position is not None:
        b.position = body.position
    s.commit()
    out = block_dict(b)
    s.close()
    return out


@app.delete("/api/blocks/{block_id}")
def delete_block(block_id: int):
    s = get_session()
    b = s.get(Block, block_id)
    if not b:
        s.close()
        raise HTTPException(404, "Block not found")
    s.delete(b)
    s.commit()
    s.close()
    return {"deleted": block_id}


# ---------- tasks / kanban ----------
@app.get("/api/tasks")
def list_tasks(status: str | None = None, board: str | None = None):
    s = get_session()
    q = s.query(Task)
    if status:
        q = q.filter(Task.status == status)
    if board:
        q = q.filter(Task.board == board)
    out = [task_dict(t) for t in q.order_by(Task.id).all()]
    s.close()
    return out


@app.get("/api/kanban")
def kanban(board: str | None = None):
    s = get_session()
    q = s.query(Task)
    if board:
        q = q.filter(Task.board == board)
    tasks = q.order_by(Task.id).all()
    s.close()
    return {st: [task_dict(t) for t in tasks if t.status == st]
            for st in ("todo", "in_progress", "done")}


@app.post("/api/tasks", status_code=201)
def create_task(body: TaskIn):
    if body.status not in TASK_STATUSES:
        raise HTTPException(400, "Invalid status")
    s = get_session()
    t = Task(title=body.title, status=body.status, priority=body.priority,
             due_date=body.due_date, board=body.board, page_id=body.page_id, created_at=now())
    s.add(t)
    s.commit()
    s.refresh(t)
    out = task_dict(t)
    s.close()
    return out


@app.put("/api/tasks/{task_id}")
def update_task(task_id: int, body: TaskUpdate):
    s = get_session()
    t = s.get(Task, task_id)
    if not t:
        s.close()
        raise HTTPException(404, "Task not found")
    if body.status is not None:
        if body.status not in TASK_STATUSES:
            s.close()
            raise HTTPException(400, "Invalid status")
        t.status = body.status
    if body.title is not None:
        t.title = body.title
    if body.priority is not None:
        t.priority = body.priority
    if body.due_date is not None:
        t.due_date = body.due_date
    if body.board is not None:
        t.board = body.board
    s.commit()
    out = task_dict(t)
    s.close()
    return out


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int):
    s = get_session()
    t = s.get(Task, task_id)
    if not t:
        s.close()
        raise HTTPException(404, "Task not found")
    s.delete(t)
    s.commit()
    s.close()
    return {"deleted": task_id}


# ---------- tables ----------
@app.post("/api/tables", status_code=201)
def create_table(body: TableIn):
    s = get_session()
    t = DataTable(name=body.name, page_id=body.page_id, columns=body.columns)
    s.add(t)
    s.commit()
    s.refresh(t)
    out = table_dict(t)
    s.close()
    return out


@app.get("/api/tables")
def list_tables():
    s = get_session()
    out = [table_dict(t) for t in s.query(DataTable).all()]
    s.close()
    return out


@app.get("/api/tables/{table_id}")
def get_table(table_id: int):
    s = get_session()
    t = s.get(DataTable, table_id)
    if not t:
        s.close()
        raise HTTPException(404, "Table not found")
    out = table_dict(t)
    s.close()
    return out


@app.post("/api/tables/{table_id}/rows", status_code=201)
def add_row(table_id: int, body: RowIn):
    s = get_session()
    t = s.get(DataTable, table_id)
    if not t:
        s.close()
        raise HTTPException(404, "Table not found")
    r = TableRow(table_id=table_id, data=json.dumps(body.data))
    s.add(r)
    s.commit()
    s.refresh(r)
    out = {"id": r.id, "data": json.loads(r.data)}
    s.close()
    return out


@app.delete("/api/tables/{table_id}")
def delete_table(table_id: int):
    s = get_session()
    t = s.get(DataTable, table_id)
    if not t:
        s.close()
        raise HTTPException(404, "Table not found")
    s.delete(t)
    s.commit()
    s.close()
    return {"deleted": table_id}


# ---------- search ----------
@app.get("/api/search")
def search(q: str = Query("", min_length=1)):
    s = get_session()
    like = f"%{q}%"
    pages = s.query(Page).filter(
        or_(Page.title.ilike(like), Page.tags.ilike(like))).all()
    blocks = s.query(Block).filter(Block.content.ilike(like)).all()
    tasks = s.query(Task).filter(Task.title.ilike(like)).all()
    s.close()
    return {
        "query": q,
        "pages": [page_dict(p) for p in pages],
        "blocks": [{"id": b.id, "page_id": b.page_id, "type": b.type, "content": b.content}
                   for b in blocks],
        "tasks": [task_dict(t) for t in tasks],
    }


# ---------- templates ----------
@app.get("/api/templates")
def list_templates():
    return [{"key": k, "title": v["title"], "icon": v["icon"]}
            for k, v in TEMPLATES.items()]


@app.post("/api/templates/{name}/create", status_code=201)
def create_from_template(name: str):
    if name not in TEMPLATES:
        raise HTTPException(404, "Template not found")
    tpl = TEMPLATES[name]
    s = get_session()
    p = Page(title=tpl["title"], icon=tpl["icon"], created_at=now(), updated_at=now())
    s.add(p)
    s.flush()
    for i, (btype, content, lang) in enumerate(tpl["blocks"]):
        s.add(Block(page_id=p.id, type=btype, content=content, language=lang, position=i))
    s.commit()
    s.refresh(p)
    out = page_dict(p)
    out["blocks"] = [block_dict(b) for b in
                     s.query(Block).filter(Block.page_id == p.id).order_by(Block.position).all()]
    s.close()
    return out


def safe_filename(title: str, page_id: int) -> str:
    """ASCII-only filename for Content-Disposition (emoji break latin-1 headers)."""
    safe = "".join(c if c.isascii() and (c.isalnum() or c in " -_") else "_" for c in title).strip()
    safe = safe.replace(" ", "_") or f"page_{page_id}"
    return safe


# ---------- export ----------
def page_to_markdown(page_id: int):
    s = get_session()
    p = s.get(Page, page_id)
    if not p:
        s.close()
        raise HTTPException(404, "Page not found")
    blocks = s.query(Block).filter(Block.page_id == page_id).order_by(Block.position, Block.id).all()
    lines = [f"# {p.title}", ""]
    if p.tags:
        lines.append(f"Tags: {p.tags}")
        lines.append("")
    n = 0
    for b in blocks:
        c = b.content
        if b.type == "h1":
            lines.append(f"# {c}")
        elif b.type == "h2":
            lines.append(f"## {c}")
        elif b.type == "h3":
            lines.append(f"### {c}")
        elif b.type == "todo":
            lines.append(f"- [{'x' if b.checked else ' '}] {c}")
        elif b.type == "bullet":
            lines.append(f"- {c}")
        elif b.type == "numbered":
            n += 1
            lines.append(f"{n}. {c}")
        elif b.type == "quote":
            lines.append(f"> {c}")
        elif b.type == "code":
            lines.append(f"```{b.language}\n{c}\n```")
        elif b.type == "divider":
            lines.append("---")
        elif b.type == "table":
            lines.append(c)
        else:
            lines.append(c)
            n = 0
        lines.append("")
    s.close()
    return p.title, "\n".join(lines)


@app.get("/api/pages/{page_id}/export")
def export_page(page_id: int, format: str = "markdown"):
    title, md = page_to_markdown(page_id)
    if format == "markdown":
        return Response(content=md, media_type="text/markdown",
                        headers={"Content-Disposition": f'attachment; filename="{safe_filename(title, page_id)}.md"'})
    if format == "pdf":
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4)
        styles = getSampleStyleSheet()
        story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
        for line in md.split("\n"):
            if line.strip():
                story.append(Paragraph(line.replace("<", "&lt;").replace(">", "&gt;"),
                                       styles["Normal"]))
                story.append(Spacer(1, 4))
        doc.build(story)
        buf.seek(0)
        return StreamingResponse(buf, media_type="application/pdf",
                                 headers={"Content-Disposition": f'attachment; filename="{safe_filename(title, page_id)}.pdf"'})
    raise HTTPException(400, "format must be markdown or pdf")


@app.get("/api/stats")
def stats():
    s = get_session()
    out = {"pages": s.query(Page).count(), "blocks": s.query(Block).count(),
           "tasks": s.query(Task).count(),
           "tasks_done": s.query(Task).filter(Task.status == "done").count(),
           "tables": s.query(DataTable).count()}
    s.close()
    return out


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "free-workspace"}


app.mount("/", StaticFiles(directory="static", html=True), name="static")
