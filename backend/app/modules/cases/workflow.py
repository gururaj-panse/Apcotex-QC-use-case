from fastapi import HTTPException
from sqlalchemy import select

from app.modules.cases.models import CaseVersion, Job, now


def submission_errors(data):
    errors = []
    actions = [a for a in data.get("actions", []) if a.get("included", True)]
    if not data.get("summaryReviewed"):
        errors.append("Summary review required")
    verified = {
        e["id"]
        for e in data.get("evidence", [])
        if e.get("reviewed")
        and e.get("finding", "").strip()
        and e.get("kind") in ("Verified fact", "Calculated finding")
    }
    if not any(
        c.get("status") == "Validated" and any(e in c.get("evidence", "") for e in verified)
        for c in data.get("causes", [])
    ):
        errors.append("A validated cause must cite reviewed current-case evidence")
    if not data.get("occurrence", "").strip() or not data.get("escape", "").strip():
        errors.append("Occurrence and outflow conclusions required")
    causes = {c["id"] for c in data.get("causes", []) if c.get("status") != "Eliminated"}
    if not actions or any(
        not a.get("description", "").strip()
        or not a.get("owner", "").strip()
        or not (a.get("due") or "").strip()
        or a.get("causeId") not in causes
        for a in actions
    ):
        errors.append("Complete cause-linked actions, responsibilities and target dates")
    return errors


def closure_errors(data):
    errors = []
    actions = [a for a in data.get("actions", []) if a.get("included", True)]
    if data.get("status") != "Approved":
        errors.append("Combined approval required")
    if not actions or any(
        not a.get("verified")
        or (not a.get("proof", "").strip() and not a.get("implementationFiles"))
        for a in actions
    ):
        errors.append("Verified implementation evidence required")
    supplies = data.get("supplies", [])
    if len(supplies) != 3 or any(
        s.get("result") != "Satisfactory"
        or not s.get("reference", "").strip()
        or (not s.get("evidence", "").strip() and not s.get("evidenceFiles"))
        for s in supplies
    ):
        errors.append("Three satisfactory documented supplies required")
    return errors


def check_version(case, expected):
    if case.version != expected:
        raise HTTPException(409, "Case changed in another session; reload before editing")


def record_change(db, case, data, actor, event, eligible=False):
    data = dict(data)
    stamp = now().isoformat()
    data["activity"] = [
        {"at": stamp, "actor": actor, "text": event},
        *case.data.get("activity", []),
    ]
    case.version += 1
    data["version"] = case.version
    case.data = data
    case.eligible = eligible
    case.updated_at = now()
    db.add(
        CaseVersion(complaint_id=case.id, version=case.version, data=data, actor=actor, event=event)
    )
    for pending in db.scalars(
        select(Job).where(
            Job.target_id == case.id,
            Job.kind.in_(["index", "retract"]),
            Job.status.in_(["queued", "blocked"]),
        )
    ):
        pending.status = "superseded"
    if eligible:
        db.add(Job(kind="index", target_id=case.id, details={"version": case.version}))
    elif case.indexed_version is not None:
        db.add(Job(kind="retract", target_id=case.id))
    db.commit()
    db.refresh(case)
    return case.data
