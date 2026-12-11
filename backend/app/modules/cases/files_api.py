from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_session
from app.modules.auth.dependencies import csrf_guard, current_user, require
from app.modules.auth.models import User
from app.modules.auth.permissions import PERMISSIONS
from app.modules.cases.models import Message, SourceFile
from app.modules.cases.schemas import Plant
from app.modules.knowledge.storage import file_path, save_email, save_source, source_ref

router = APIRouter(tags=["sources"])


async def limited(file):
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(413, "Upload too large")
    return content


@router.put("/files/{source_id}", dependencies=[Depends(csrf_guard)])
async def upload_file(
    source_id: str,
    plant: Plant,
    file: UploadFile = File(...),
    db: Session = Depends(get_session),
    user: User = Depends(require("investigations")),
):
    try:
        source = save_source(
            db,
            file.filename or "source",
            await limited(file),
            plant,
            user.username,
            source_id=source_id,
        )
    except ValueError:
        raise HTTPException(422, "Invalid source identifier") from None
    db.commit()
    return source_ref(source)


@router.get("/files/{source_id}")
def download(
    source_id: str, db: Session = Depends(get_session), user: User = Depends(current_user)
):
    if not PERMISSIONS[user.role].intersection({"investigations", "communications", "approvals"}):
        raise HTTPException(403, "Permission denied")
    source = db.get(SourceFile, source_id)
    if not source:
        raise HTTPException(404, "Source not found")
    return FileResponse(
        file_path(source.sha256),
        filename=source.name,
        media_type="application/octet-stream",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.get("/sources/{source_id}")
def parsed_source(
    source_id: str, db: Session = Depends(get_session), user: User = Depends(current_user)
):
    if not PERMISSIONS[user.role].intersection({"investigations", "approvals"}):
        raise HTTPException(403, "Permission denied")
    source = db.get(SourceFile, source_id)
    if not source:
        raise HTTPException(404, "Source not found")
    return {
        **source_ref(source),
        "plant": source.plant,
        "sha256": source.sha256,
        "status": source.parse_status,
        "parsed": source.parsed,
    }


@router.post("/communications/import", dependencies=[Depends(csrf_guard)])
async def upload_emails(
    plant: Plant,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_session),
    user: User = Depends(require("communications")),
    customer: str = Form(default="", max_length=500),
    batch: str = Form(default="", max_length=500),
):
    if len(files) > 30:
        raise HTTPException(422, "Import at most 30 messages per batch")
    result = []
    for file in files:
        if Path(file.filename or "").suffix.lower() != ".eml":
            result.append({"name": file.filename, "status": "failed", "reason": "EML_REQUIRED"})
            continue
        try:
            message, status = save_email(
                db,
                file.filename,
                await limited(file),
                plant,
                user.username,
                customer=customer.strip(),
                batch=batch.strip(),
            )
            db.commit()
            result.append({"name": file.filename, "status": status, "message": message.data})
        except Exception:
            db.rollback()
            result.append(
                {
                    "name": file.filename,
                    "status": "failed",
                    "reason": "EMAIL_PARSE_OR_STORAGE_FAILED",
                }
            )
    return result


@router.put("/communications/{message_id}", dependencies=[Depends(csrf_guard)])
def edit_message(
    message_id: str,
    body: dict,
    db: Session = Depends(get_session),
    user: User = Depends(require("communications")),
):
    message = db.get(Message, message_id)
    if not message:
        raise HTTPException(404, "Message not found")
    updated = dict(message.data)
    for key in ("customer", "order", "product", "batch"):
        if key in body:
            if not isinstance(body[key], str) or len(body[key]) > 500:
                raise HTTPException(422, "Invalid association")
            updated[key] = body[key]
    updated["reviewed"] = body.get("reviewed") is True
    message.data = updated
    db.commit()
    return message.data
