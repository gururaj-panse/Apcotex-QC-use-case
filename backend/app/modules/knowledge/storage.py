import hashlib
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import func, select

from app.core.config import settings
from app.modules.cases.models import Job, Message, SourceFile
from app.modules.knowledge.parsers import parse_eml


def file_path(digest):
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("Invalid digest")
    return settings.storage_root / "files" / digest[:2] / digest


def save_source(db, name, data, plant, actor, source_id=None, original_path="", queue=True):
    if plant not in ("Valia", "Taloja"):
        raise HTTPException(422, "Plant must be Valia or Taloja")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "File exceeds configured upload limit")
    source_id = str(UUID(source_id)) if source_id else str(uuid4())
    digest = hashlib.sha256(data).hexdigest()
    existing = db.get(SourceFile, source_id)
    if existing:
        if existing.sha256 != digest or existing.plant != plant:
            raise HTTPException(409, "Source ID already exists")
        return existing
    target = file_path(digest)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Content-addressed bytes are immutable; existing identical originals are reused.
    if not target.exists():
        try:
            with target.open("xb") as stream:
                stream.write(data)
        except FileExistsError:
            pass
    source = SourceFile(
        id=source_id,
        plant=plant,
        name=name.replace("\\", "/").split("/")[-1],
        sha256=digest,
        size=len(data),
        created_by=actor,
        original_path=original_path,
    )
    db.add(source)
    db.flush()
    if queue:
        db.add(Job(kind="parse", target_id=source.id))
    return source


def source_ref(source):
    return {"id": source.id, "name": source.name, "size": source.size}


def save_email(db, name, data, plant, actor, original_source=None, *, customer="", batch=""):
    digest = hashlib.sha256(data).hexdigest()
    parsed, attachments = parse_eml(data)
    if db.get_bind().dialect.name == "postgresql":
        # Serialize identical concurrent imports before checking the database uniqueness guard.
        identity = int(hashlib.sha256((plant + digest).encode()).hexdigest()[:15], 16)
        db.execute(select(func.pg_advisory_xact_lock(identity)))
    existing = db.scalar(select(Message).where(Message.plant == plant, Message.sha256 == digest))
    if existing:
        return existing, "duplicate"
    same_id = (
        db.scalar(
            select(Message).where(Message.plant == plant, Message.message_id == parsed["messageId"])
        )
        if parsed["messageId"]
        else None
    )
    original = original_source or save_source(db, name, data, plant, actor, queue=False)
    parsed.update(
        {
            "id": original.id,
            "plant": plant,
            "hash": digest,
            "customer": customer,
            "batch": batch,
            "original": source_ref(original),
            "attachments": [],
        }
    )
    for attachment_name, content in attachments:
        attached = save_source(db, attachment_name, content, plant, actor)
        parsed["attachments"].append(source_ref(attached))
    if same_id:
        parsed["associationWarning"] = "MESSAGE_ID_CONFLICT_REVIEW_REQUIRED"
    original.parse_status = "review_required"
    original.parsed = {
        "warnings": ["EMAIL_ASSOCIATIONS_REQUIRE_REVIEW"],
        "message_id": original.id,
    }
    message = Message(
        id=original.id, plant=plant, sha256=digest, message_id=parsed["messageId"], data=parsed
    )
    db.add(message)
    return message, "conflict" if same_id else "imported"
