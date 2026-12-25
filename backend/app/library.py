import hashlib
from .db import Doc, Chunk
from .ingestion import chunks
from . import retrieval as ret


def describe(d):
    return dict(id=d.id, name=d.name, status=d.status, workspace=d.workspace)


def evidence(db, workspace, doc_id=None):
    query = (
        db.query(Chunk, Doc)
        .join(Doc)
        .filter(Doc.workspace == workspace, Doc.status == "ready")
    )
    if doc_id:
        query = query.filter(Doc.id == doc_id)
    return [
        dict(id=c.id, document=d.name, doc_id=d.id, location=c.location, text=c.text)
        for c, d in query.order_by(Chunk.id)
    ]


def ingest(db, client, workspace, name, data):
    digest = hashlib.sha256(data).hexdigest()
    old = db.query(Doc).filter_by(workspace=workspace, digest=digest).first()
    if old:
        return dict(describe(old), duplicate=True)
    parts = chunks(name, data)
    if db.info.get("cloud") and (
        len(parts) + db.query(Chunk).count() > 160
        or db.query(Doc).count() >= 12
        or any(len(p["text"]) > 8000 for p in parts)
    ):
        return dict(name=name,status="invalid",error="Use smaller documents. Limit of 12 files and 160 passages per session.")
    doc = Doc(workspace=workspace, name=name, digest=digest, status="indexing")
    db.add(doc)
    db.flush()
    rows = [Chunk(doc=doc.id, **part) for part in parts]
    db.add_all(rows)
    db.commit()
    try:
        ret.put(client, [dict(id=c.id, text=c.text) for c in rows])
        doc.status = "ready"
    except Exception:
        doc.status = "failed"
    db.commit()
    return describe(doc)


def delete(db, client, doc):
    doc.status = "deleting"
    db.commit()
    rows = db.query(Chunk).filter_by(doc=doc.id)
    ret.remove(client, [c.id for c in rows])
    rows.delete()
    db.delete(doc)
    db.commit()
