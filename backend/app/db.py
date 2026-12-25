import os, uuid
from sqlalchemy import create_engine, Column, String, JSON, ForeignKey, UniqueConstraint
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


def key():
    return Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))


class Workspace(Base):
    __tablename__ = "workspaces"
    id = key()
    name = Column(String, unique=True)


class Doc(Base):
    __tablename__ = "documents"
    id = key()
    workspace = Column(String, ForeignKey("workspaces.id"))
    name = Column(String)
    digest = Column(String)
    status = Column(String)
    __table_args__ = (UniqueConstraint("workspace", "digest"),)


class Chunk(Base):
    __tablename__ = "chunks"
    id = key()
    doc = Column(String, ForeignKey("documents.id"))
    location = Column(String)
    text = Column(String)


class Turn(Base):
    __tablename__ = "turns"
    id = key()
    workspace = Column(String, ForeignKey("workspaces.id"))
    session = Column(String)
    question = Column(String)
    result = Column(JSON)
    feedback = Column(String)
    created = Column(String)


class Run(Base):
    __tablename__ = "runs"
    id = key()
    result = Column(JSON)


def connect(url, **options):
    engine = create_engine(url, pool_pre_ping=True, **options)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)
