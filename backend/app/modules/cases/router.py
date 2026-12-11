from copy import deepcopy

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.modules.auth.dependencies import csrf_guard, require
from app.modules.auth.models import User
from app.modules.auth.permissions import PERMISSIONS
from app.modules.cases.models import (
    CaseVersion,
    Complaint,
    Message,
    RuntimeSettings,
    SourceFile,
    now,
)
from app.modules.cases.schemas import CaseData, ReviewDecision, UpdateCase
from app.modules.cases.workflow import (
    check_version,
    closure_errors,
    record_change,
    submission_errors,
)
from app.modules.knowledge.parsers import message_time, unquoted

router = APIRouter(tags=["complaints"])


def get_case(db, case_id):
    case = db.scalar(select(Complaint).where(Complaint.id == case_id).with_for_update())
    if not case:
        raise HTTPException(404, "Complaint not found")
    if case.data.get("importExcludedReason"):
        raise HTTPException(410, "Imported row archived during source reconciliation")
    return case


def associations(db, data):
    implementation_files = [
        file for action in data.get("actions", []) for file in action.get("implementationFiles", [])
    ]
    supply_files = [
        file for supply in data.get("supplies", []) for file in supply.get("evidenceFiles", [])
    ]
    for file in [*data["files"], *data["evidence"], *implementation_files, *supply_files]:
        source = db.get(SourceFile, file["id"])
        if not source or source.plant != data["site"]:
            raise HTTPException(422, "Source is missing or belongs to another plant")
    for message_id in data["emailIds"]:
        message = db.get(Message, message_id)
        if not message or message.plant != data["site"]:
            raise HTTPException(422, "Email is missing or belongs to another plant")


@router.get("/workspace")
def workspace(db: Session = Depends(get_session), user: User = Depends(require("overview"))):
    cases = []
    for case in db.scalars(select(Complaint).order_by(Complaint.updated_at.desc())):
        if case.data.get("importExcludedReason"):
            continue
        data = deepcopy(case.data)
        data["version"] = case.version
        if user.role == "Admin":
            data["rcaAssessment"] = None
            # Reports/overview only: no raw investigation evidence, communications or RCA.
            for key in (
                "notes",
                "other",
                "occurrence",
                "escape",
                "preventive",
                "effectiveness",
                "approvedCommunicationContext",
            ):
                data[key] = ""
            for key in (
                "files",
                "emailIds",
                "evidence",
                "requests",
                "causes",
                "actions",
                "whys",
                "sourceRefs",
                "conflicts",
                "numericFindings",
                "generationRefs",
                "activity",
            ):
                data[key] = []
        cases.append(data)
    config = db.get(RuntimeSettings, "llm")
    linked_messages = {i for c in cases for i in c.get("emailIds", [])}
    return {
        "version": 1,
        "complaints": cases,
        "emails": [
            m.data
            for m in db.scalars(select(Message))
            if "communications" in PERMISSIONS[user.role]
            or ("approve" in PERMISSIONS[user.role] and m.id in linked_messages)
        ],
        "settings": config.data
        if config and config.data.get("provider") == "OpenAI" and user.role == "Admin"
        else {"provider": "OpenAI", "model": ""},
    }


@router.post("/complaints", status_code=201, dependencies=[Depends(csrf_guard)])
def register(
    body: CaseData, db: Session = Depends(get_session), user: User = Depends(require("complaints"))
):
    if db.get(Complaint, body.id):
        raise HTTPException(409, "Complaint ID already exists")
    if body.status != "Investigation" or body.approvedAt or body.approvedRevision:
        raise HTTPException(422, "New complaints must start unapproved")
    data = body.model_dump()
    associations(db, data)
    data.update(
        {
            "owner": user.username,
            "version": 1,
            "revision": 1,
            "activity": [
                {"at": now().isoformat(), "actor": user.username, "text": "Complaint registered"}
            ],
        }
    )
    db.add(Complaint(id=body.id, plant=body.site, data=data))
    db.flush()
    db.add(
        CaseVersion(
            complaint_id=body.id, version=1, data=data, actor=user.username, event="Registered"
        )
    )
    db.commit()
    return data


@router.put("/complaints/{case_id}", dependencies=[Depends(csrf_guard)])
def update(
    case_id: str,
    body: UpdateCase,
    db: Session = Depends(get_session),
    user: User = Depends(require("investigations")),
):
    case = get_case(db, case_id)
    check_version(case, body.expected_version)
    data = body.data.model_dump()
    old = case.data
    if data["id"] != case.id or data["site"] != case.plant:
        raise HTTPException(422, "Case identity and plant are immutable")
    if old["status"] == "Closed":
        raise HTTPException(409, "Case is locked for editing")
    associations(db, data)
    for key in (
        "approvedAt",
        "approvedRevision",
        "closedAt",
        "sourceRefs",
        "conflicts",
        "legacyStatus",
        "generationRefs",
        "numericFindings",
        "approvedCommunicationContext",
    ):
        if data.get(key) != old.get(key):
            raise HTTPException(403, f"Server-controlled field: {key}")
    if old["status"] in ("Awaiting approval", "Approved"):
        if old["status"] == "Approved" and data["status"] == "Investigation":
            data.update(
                {
                    "approvedAt": None,
                    "approvedRevision": None,
                    "revision": old["revision"] + 1,
                    "summaryReviewed": False,
                }
            )
            return record_change(
                db, case, data, user.username, "New revision opened; eligibility revoked"
            )
        verification_fields = {"actions", "effectiveness", "supplies", "feedback"}
        editable = verification_fields | {"activity", "version"}
        if data["status"] != old["status"]:
            raise HTTPException(409, "Only effectiveness can be updated on this complaint")
        for key in old:
            if key not in editable and data.get(key) != old.get(key):
                raise HTTPException(409, "Only effectiveness can be updated on this complaint")
        # An effectiveness update can add verification data to the submitted action plan.
        if [
            {
                "included": True,
                **{
                    k: v
                    for k, v in a.items()
                    if k not in ("proof", "verified", "implementationFiles")
                },
            }
            for a in data["actions"]
        ] != [
            {
                "included": True,
                **{
                    k: v
                    for k, v in a.items()
                    if k not in ("proof", "verified", "implementationFiles")
                },
            }
            for a in old["actions"]
        ]:
            raise HTTPException(409, "Submitted action plan is locked")
        return record_change(
            db,
            case,
            {**old, **{key: data[key] for key in verification_fields}},
            user.username,
            "Effectiveness updated",
            eligible=old["status"] == "Approved",
        )
    if data["status"] not in ("Investigation", "Returned", "Awaiting approval"):
        raise HTTPException(403, "Manager approval is required")
    if data["status"] == "Awaiting approval":
        errors = submission_errors(data)
        if errors:
            raise HTTPException(422, errors)
    return record_change(
        db,
        case,
        data,
        user.username,
        "Investigation updated / package submitted"
        if data["status"] == "Awaiting approval"
        else "Investigation updated",
    )


@router.post("/complaints/{case_id}/review", dependencies=[Depends(csrf_guard)])
def review(
    case_id: str,
    body: ReviewDecision,
    db: Session = Depends(get_session),
    user: User = Depends(require("approve")),
):
    case = get_case(db, case_id)
    check_version(case, body.expected_version)
    data = deepcopy(case.data)
    if body.action == "approve":
        if data["status"] != "Awaiting approval":
            raise HTTPException(409, "Package is not awaiting approval")
        errors = submission_errors(data)
        if errors:
            raise HTTPException(422, errors)
        data.update(
            {
                "status": "Approved",
                "approvedAt": now().isoformat(),
                "approvedRevision": data["revision"],
                "reviewComment": "",
            }
        )
    elif body.action == "validate_history":
        if not case.historical or not body.attest or not body.comment.strip():
            raise HTTPException(422, "Explicit historical review and comments required")
        if data.get("conflicts"):
            selected = next(
                (r for r in data["sourceRefs"] if r["id"] == body.chosen_source_id), None
            )
            if not selected:
                raise HTTPException(422, "Select the reviewed authoritative source version")
            from app.modules.knowledge.ingestion import register_rows

            source = db.get(SourceFile, selected["id"])
            chosen = next(
                (
                    r
                    for r in register_rows(source)
                    if r["sheet"] == selected["sheet"] and r["row"] == selected["row"]
                ),
                None,
            )
            if not chosen:
                raise HTTPException(422, "Selected source row cannot be located")
            data.update(
                {
                    "statement": chosen["statement"],
                    "occurrence": chosen["rca"],
                    "legacyStatus": chosen["legacy_status"],
                    "conflicts": [],
                    "causes": [
                        {
                            "id": "legacy-cause",
                            "description": chosen["rca"],
                            "outflow": "See reviewed source",
                            "evidence": f"{source.id} {selected['sheet']} row {selected['row']}",
                            "status": "Hypothesis",
                        }
                    ],
                }
            )
        if (
            not data.get("legacyStatus", "").strip().lower().startswith("closed")
            or not data.get("occurrence", "").strip()
        ):
            raise HTTPException(
                422, "Only resolved historical records with documented RCA can be validated"
            )
        if not data.get("sourceRefs"):
            raise HTTPException(422, "Historical source references required")
        for cause in data["causes"]:
            cause["status"] = "Validated"
        data.update(
            {
                "status": "Approved",
                "approvedAt": now().isoformat(),
                "approvedRevision": data["revision"],
                "reviewComment": body.comment,
            }
        )
    elif body.action == "return":
        if data["status"] != "Awaiting approval" or not body.comment.strip():
            raise HTTPException(422, "Pending package and return comments required")
        data.update({"status": "Returned", "reviewComment": body.comment})
    elif body.action == "close":
        errors = closure_errors(data)
        if errors:
            raise HTTPException(422, errors)
        data.update({"status": "Closed", "closedAt": now().isoformat()})
    elif body.action == "reopen":
        data.update(
            {
                "status": "Investigation",
                "approvedAt": None,
                "approvedRevision": None,
                "closedAt": None,
                "revision": data["revision"] + 1,
                "summaryReviewed": False,
            }
        )
    eligible = data["status"] in ("Approved", "Closed")
    if eligible:
        messages = [db.get(Message, i) for i in data["emailIds"]]
        messages = sorted(
            (m for m in messages if m and m.plant == case.plant),
            key=lambda m: message_time(m.data.get("date", "")),
        )
        data["approvedCommunicationContext"] = "\n".join(
            f"{m.id} {m.data['date']} Statement, not independently verified: "
            f"{unquoted(m.data['body'])[:1500]}"
            for m in messages
            if m and m.data.get("reviewed")
        )
    return record_change(
        db, case, data, user.username, f"Manager decision: {body.action}", eligible
    )


@router.put("/settings", dependencies=[Depends(csrf_guard)])
def configure(
    body: dict, db: Session = Depends(get_session), user: User = Depends(require("settings"))
):
    model = body.get("model", "")
    if not isinstance(model, str) or len(model) > 100:
        raise HTTPException(422, "Invalid model identifier")
    row = db.get(RuntimeSettings, "llm") or RuntimeSettings(id="llm")
    row.data = {"provider": "OpenAI", "model": model}
    db.add(row)
    db.commit()
    return row.data
