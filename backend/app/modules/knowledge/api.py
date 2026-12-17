import hashlib
import json
from copy import deepcopy
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_session
from app.modules.auth.dependencies import csrf_guard, require
from app.modules.auth.models import User
from app.modules.cases.models import Generation, Job, RuntimeSettings
from app.modules.cases.router import get_case
from app.modules.cases.schemas import (
    AutomaticComparison,
    CapaOutput,
    NumericComparison,
    Plant,
    RcaOutput,
)
from app.modules.cases.workflow import check_version, record_change
from app.modules.knowledge.automatic_comparison import automatic_compare
from app.modules.knowledge.complaint_workbook import workbook_evidence
from app.modules.knowledge.context import context_for
from app.modules.knowledge.llm import ProviderUnavailable, generate
from app.modules.knowledge.numerical import compare
from app.modules.knowledge.vectors import retrieve, retrieve_by_field

router = APIRouter(tags=["RAG and generation"])


class RetrievalRequest(BaseModel):
    plant_scope: Plant | Literal["both"] | None = None
    filters: dict[str, str] = Field(default_factory=dict)


class GenerationRequest(RetrievalRequest):
    expected_version: int | None = None
    cause_id: str | None = None


class HistoricalSearchRequest(RetrievalRequest):
    basis: Literal["semantic", "customer", "product", "category"] = "semantic"


@router.post("/complaints/{case_id}/retrieve", dependencies=[Depends(csrf_guard)])
def retrieval(
    case_id: str,
    body: HistoricalSearchRequest,
    db: Session = Depends(get_session),
    user: User = Depends(require("investigations")),
):
    case = get_case(db, case_id)
    try:
        scope = body.plant_scope or case.plant
        if body.basis != "semantic":
            return retrieve_by_field(db, case, scope, body.basis, body.filters)
        return retrieve(
            db,
            " ".join([case.data["product"], case.data["statement"], case.data.get("batch", "")]),
            scope,
            body.filters,
            case.id,
        )
    except ProviderUnavailable as e:
        raise HTTPException(503, str(e)) from None
    except Exception:
        raise HTTPException(
            502, "Retrieval service failed; no fallback evidence was generated"
        ) from None


@router.post("/complaints/{case_id}/generate/{task}", dependencies=[Depends(csrf_guard)])
def generation(
    case_id: str,
    task: str,
    body: GenerationRequest,
    db: Session = Depends(get_session),
    user: User = Depends(require("investigations")),
):
    if task not in ("rca", "capa"):
        raise HTTPException(404, "Unknown generation stage")
    case = get_case(db, case_id)
    check_version(case, body.expected_version)
    if case.data["status"] not in ("Investigation", "Returned"):
        raise HTTPException(409, "Only editable investigations can generate drafts")
    if not settings.openai_api_key:
        raise HTTPException(503, "OPENAI_API_KEY_REQUIRED; no simulated response is available")
    if not case.data["summaryReviewed"]:
        raise HTTPException(422, "Review complaint summary before generation")
    selected_cause = None
    if task == "capa":
        available = {c["id"]: c for c in case.data.get("causes", []) if c["status"] != "Eliminated"}
        if not available:
            raise HTTPException(422, "Save an RCA cause before generating CAPA")
        selected_cause = available.get(body.cause_id) if body.cause_id else None
        if not body.cause_id and len(available) == 1:
            selected_cause = next(iter(available.values()))
        if selected_cause is None:
            raise HTTPException(422, "Select a current RCA cause for CAPA")
    config = db.get(RuntimeSettings, "llm")
    model = (
        config.data.get("model") if config and config.data.get("provider") == "OpenAI" else ""
    ) or settings.openai_model
    plant_scope = body.plant_scope or case.plant
    try:
        history = retrieve(
            db,
            f"{case.data['product']} {case.data['statement']}",
            plant_scope,
            body.filters,
            case.id,
        )
        context = context_for(db, case, history)
        context["historical_plant_scope"] = plant_scope
        if selected_cause is not None:
            context["complaint"]["causes"] = [selected_cause]
    except ProviderUnavailable as e:
        raise HTTPException(503, str(e)) from None
    except Exception:
        raise HTTPException(502, "Context retrieval failed; generation was not attempted") from None
    snapshot = json.dumps(context, sort_keys=True, ensure_ascii=False)
    run = Generation(
        complaint_id=case.id,
        version=case.version,
        task=task,
        model=model,
        context=context,
        context_hash=hashlib.sha256(snapshot.encode()).hexdigest(),
    )
    db.add(run)
    db.flush()
    try:
        output, usage = generate(task, context, RcaOutput if task == "rca" else CapaOutput, model)
        if task == "rca":
            allowed = set(context["allowed_reference_ids"])
            references = [ref for c in output["causes"] for ref in c["evidence_refs"]]
            references.extend(output["assessment"]["evidence_refs"])
            if any(ref not in allowed for ref in references):
                raise ValueError("UNKNOWN_EVIDENCE_REFERENCE")
        if selected_cause is not None:
            output["actions"] = [
                {**action, "causeId": selected_cause["id"]} for action in output["actions"]
            ]
        run.result = output
        run.usage = usage
        data = deepcopy(case.data)
        data["generationRefs"] = [*data.get("generationRefs", []), run.id]
        if task == "rca":
            data["causes"] = [
                {
                    "id": str(uuid4()),
                    "description": f"{c['group']}: {c['description']}",
                    "outflow": c["outflow"],
                    "evidence": "References (not validation): "
                    + ", ".join(c["evidence_refs"])
                    + "; Verify: "
                    + c["verification_test"],
                    "status": "Hypothesis",
                }
                for c in output["causes"]
            ]
            data.update(
                {
                    "whys": output["whys"],
                    "occurrence": output["occurrence"],
                    "escape": output["escape"],
                    "rcaAssessment": output["assessment"],
                    "actions": [],
                    "notes": data.get("notes", "")
                    + "\nGenerated analysis (draft): "
                    + output["analysis"]
                    + "\nProposed preliminary corrections: "
                    + output["preliminary"]
                    + "\nInvestigation recommendations:\n"
                    + "\n".join(output["recommendations"]),
                }
            )
        else:
            existing = [
                a for a in data.get("actions", []) if a.get("causeId") != selected_cause["id"]
            ]
            data["actions"] = existing + [
                {**a, "id": str(uuid4()), "verified": False, "proof": ""} for a in output["actions"]
            ]
            for key in ("preventive", "effectiveness"):
                if not (data.get(key) or "").strip():
                    data[key] = output[key]
        # Generation cannot approve, validate or silently close a case.
        result = record_change(
            db, case, data, user.username, f"OpenAI {task.upper()} draft generated; review required"
        )
        return {
            "complaint": result,
            "run_id": run.id,
            "retrieved": history,
            "usage": usage,
            "context_coverage": [
                {"id": e["id"], "name": e["name"], **e["coverage"]} for e in context["evidence"]
            ],
        }
    except Exception as error:
        failure_messages = {
            "CONTEXT_TOKEN_LIMIT_EXCEEDED": "The evidence exceeded the generation input limit.",
            "INCOMPLETE_OR_REFUSED_MODEL_RESPONSE": "The model did not return a complete draft.",
            "UNKNOWN_EVIDENCE_REFERENCE": "The draft cited an unknown evidence reference.",
        }
        reason = str(error)
        known_failure = failure_messages.get(reason)
        run.error_code = (
            reason
            if known_failure or isinstance(error, ProviderUnavailable)
            else type(error).__name__
        )
        db.commit()
        message = known_failure or "OpenAI generation failed."
        raise HTTPException(
            503 if isinstance(error, ProviderUnavailable) else 502,
            f"{message} The saved draft was kept. Run ID: {run.id}",
        ) from None


@router.post("/complaints/{case_id}/compare", dependencies=[Depends(csrf_guard)])
def numerical(
    case_id: str,
    body: NumericComparison,
    db: Session = Depends(get_session),
    user: User = Depends(require("investigations")),
):
    case = get_case(db, case_id)
    if case.data["status"] not in ("Investigation", "Returned"):
        raise HTTPException(409, "Case is locked")
    result = compare(db, case, body)
    data = deepcopy(case.data)
    data["numericFindings"] = [*data.get("numericFindings", []), result]
    record_change(db, case, data, user.username, "Deterministic numerical comparison recorded")
    return result


@router.post("/complaints/{case_id}/compare/automatic", dependencies=[Depends(csrf_guard)])
def automatic_numerical(
    case_id: str,
    body: AutomaticComparison,
    db: Session = Depends(get_session),
    user: User = Depends(require("investigations")),
):
    case = get_case(db, case_id)
    check_version(case, body.expected_version)
    if case.data["status"] not in ("Investigation", "Returned"):
        raise HTTPException(409, "Case is locked")
    result = automatic_compare(db, case, body)
    if result["selection_needed"] or not result["rows"]:
        return result
    previous = case.data.get("numericFindings", [])
    if any(r.get("comparison_key") == result["comparison_key"] for r in previous):
        return result
    data = deepcopy(case.data)
    data["numericFindings"] = [*previous, result]
    record_change(db, case, data, user.username, "Automatic batch/QC parameter comparison recorded")
    return result


@router.get("/complaints/{case_id}/compare/workbooks")
def workbook_comparisons(
    case_id: str,
    db: Session = Depends(get_session),
    user: User = Depends(require("investigations")),
):
    return workbook_evidence(db, get_case(db, case_id))


@router.get("/jobs")
def jobs(db: Session = Depends(get_session), user: User = Depends(require("overview"))):
    return [
        {
            "id": j.id,
            "kind": j.kind,
            "target_id": j.target_id,
            "status": j.status,
            "attempts": j.attempts,
            "details": j.details,
            "error_code": j.error_code,
        }
        for j in db.scalars(select(Job).order_by(Job.available_at.desc()).limit(500))
    ]


@router.post("/knowledge/reindex", dependencies=[Depends(csrf_guard)])
def reindex(db: Session = Depends(get_session), user: User = Depends(require("settings"))):
    from app.modules.cases.models import Complaint

    count = 0
    for case in db.scalars(select(Complaint).where(Complaint.eligible.is_(True))):
        if not db.scalar(
            select(Job.id).where(
                Job.target_id == case.id, Job.kind == "index", Job.status.in_(["queued", "running"])
            )
        ):
            db.add(Job(kind="index", target_id=case.id, details={"version": case.version}))
            count += 1
    db.commit()
    return {"queued": count}


@router.post("/jobs/{job_id}/retry", dependencies=[Depends(csrf_guard)])
def retry(
    job_id: str, db: Session = Depends(get_session), user: User = Depends(require("settings"))
):
    from app.modules.cases.models import now

    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job.status not in ("failed", "blocked"):
        raise HTTPException(409, "Only failed or blocked jobs can be retried")
    job.status = "queued"
    job.attempts = 0
    job.available_at = now()
    db.commit()
    return {"queued": True}
