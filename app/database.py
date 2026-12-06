"""Free Workspace — a free, local workspace app (pages, blocks, kanban, tables)."""
from sqlalchemy import (Boolean, Column, DateTime, ForeignKey, Integer, String,
                        Text, create_engine)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
import os

DATABASE_URL = os.environ.get("FREE_WORKSPACE_DB", "sqlite:///./workspace.db")
_engine = None
_Session = None


def get_engine(url=None):
    global _engine, _Session
    if _engine is None:
        _engine = create_engine(url or DATABASE_URL, connect_args={"check_same_thread": False})
        _Session = sessionmaker(bind=_engine)
    return _engine


def get_session():
    get_engine()
    return _Session()


Base = declarative_base()


class Page(Base):
    __tablename__ = "pages"
    id = Column(Integer, primary_key=True)
    title = Column(String(200), nullable=False, default="Untitled")
    icon = Column(String(10), default="📄")
    parent_id = Column(Integer, ForeignKey("pages.id"), nullable=True)
    tags = Column(String(300), default="")  # comma-separated
    created_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, nullable=True)
    blocks = relationship("Block", back_populates="page", cascade="all, delete-orphan")
    children = relationship("Page", backref="parent", remote_side=[id])


class Block(Base):
    __tablename__ = "blocks"
    id = Column(Integer, primary_key=True)
    page_id = Column(Integer, ForeignKey("pages.id"), nullable=False)
    type = Column(String(30), default="text")  # h1,h2,h3,text,todo,bullet,numbered,quote,code,divider,table
    content = Column(Text, default="")
    checked = Column(Boolean, default=False)
    language = Column(String(30), default="")
    position = Column(Integer, default=0)
    page = relationship("Page", back_populates="blocks")


class Task(Base):
    __tablename__ = "tasks"
    id = Column(Integer, primary_key=True)
    title = Column(String(300), nullable=False)
    status = Column(String(30), default="todo")  # todo / in_progress / done
    priority = Column(String(20), default="medium")  # low / medium / high
    due_date = Column(String(20), default="")
    board = Column(String(100), default="General")
    page_id = Column(Integer, ForeignKey("pages.id"), nullable=True)
    created_at = Column(DateTime, nullable=True)


class DataTable(Base):
    __tablename__ = "data_tables"
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    page_id = Column(Integer, ForeignKey("pages.id"), nullable=True)
    columns = Column(Text, default="Name,Status,Owner")  # comma-separated
    rows = relationship("TableRow", back_populates="table", cascade="all, delete-orphan")


class TableRow(Base):
    __tablename__ = "table_rows"
    id = Column(Integer, primary_key=True)
    table_id = Column(Integer, ForeignKey("data_tables.id"), nullable=False)
    data = Column(Text, default="{}")  # JSON object keyed by column name
    table = relationship("DataTable", back_populates="rows")


def init_db(url=None):
    engine = get_engine(url)
    Base.metadata.create_all(engine)
    return engine
