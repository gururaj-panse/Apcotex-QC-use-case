"""Actual FastAPI/worker/OpenAI/Qdrant scenario; launched only by the isolated runner."""

import json
import logging
import secrets
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.db.session import session_factory
from app.main import app
from app.modules.auth.models import User
from app.modules.auth.security import hash_password
from app.modules.cases.models import Complaint, Generation, Job, SourceFile
from app.modules.cases.schemas import CaseData
from app.modules.knowledge import vectors, worker

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples/synthetic-p8815"
OUT = FIXTURE / "live-results"
RESULT = {
    "classification": "SYNTHETIC TEST ONLY",
    "started_utc": datetime.now(timezone.utc).isoformat(),
    "checks": {},
    "runs": [],
}
PASSWORD = secrets.token_urlsafe(24)


def check(name, condition):
    RESULT["checks"][name] = bool(condition)
    if not condition:
        raise AssertionError(name)


def success(response, status=200):
    if response.status_code != status:
        raise AssertionError(f"HTTP {response.status_code}: {response.text[:600]}")
    return response.json()


def login(client, username):
    success(client.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD}))


def update(client, case):
    return success(
        client.put(
            "/api/v1/complaints/" + case["id"],
            json={"expected_version": case["version"], "data": case},
        )
    )


def drain():
    for _ in range(100):
        if not worker.run_one():
            break
    with session_factory()() as db:
        failed = list(
            db.scalars(select(Job).where(Job.status.in_(["queued", "failed", "blocked"])))
        )
        if failed:
            raise AssertionError(
                "Worker jobs incomplete: " + ", ".join(f"{j.kind}:{j.error_code}" for j in failed)
            )


def upload(client, name, plant="Taloja"):
    data = (FIXTURE / name).read_bytes()
    return success(
        client.put(
            f"/api/v1/files/{uuid4()}?plant={plant}",
            files={"file": (name, data, "application/octet-stream")},
        )
    )


def snapshot(case_id):
    with session_factory()() as db:
        case = db.get(Complaint, case_id)
        return deepcopy(case.data), case.eligible, case.indexed_version


def review(client, case, action):
    return success(
        client.post(
            f"/api/v1/complaints/{case['id']}/review",
            json={"expected_version": case["version"], "action": action},
        )
    )


def approved_history(officer, manager, plant):
    ref = upload(officer, "SYN-HISTORY-VER-01.txt", plant)
    drain()
    case = CaseData(
        id=f"SYN-HISTORY-{plant}",
        customer="SYNTHETIC Historical Paper Trial",
        product="APCOTEX P 8815",
        site=plant,
        date="2026-11-20",
        statement="SYNTHETIC analogous application trial: wrong dry/wet recipe basis "
        "reduced binder dose. "
        "Historical control only; not evidence proving a new complaint.",
        summaryReviewed=True,
        evidence=[
            {
                **ref,
                "kind": "Verified fact",
                "reviewed": True,
                "finding": "SYNTHETIC reference observations; distinct controlled test record",
            }
        ],
        causes=[
            {
                "id": "history-method",
                "description": "SYNTHETIC dry/wet binder recipe mismatch",
                "outflow": "Independent recipe-basis check missing",
                "evidence": ref["id"],
                "status": "Validated",
            }
        ],
        occurrence="SYNTHETIC reviewed historical recipe-basis error in this test control.",
        escape="SYNTHETIC independent recipe verification absent.",
        actions=[
            {
                "id": "history-action",
                "description": "Correct dry-basis recipe and check independently",
                "causeId": "history-method",
                "owner": "SYN Process Engineer",
                "due": "2026-12-04",
            }
        ],
        effectiveness="Three satisfactory synthetic supplies and controlled recipe verification",
    ).model_dump()
    case = success(officer.post("/api/v1/complaints", json=case), 201)
    check(f"{plant}_history_unapproved_not_eligible", not snapshot(case["id"])[1])
    case["status"] = "Awaiting approval"
    case = update(officer, case)
    case = review(manager, case, "approve")
    drain()
    check(f"{plant}_approved_history_indexed", snapshot(case["id"])[2] == case["version"])
    return case


def scenario():
    if not settings.qdrant_collection_prefix.startswith("apcotex_live_") or ":55441/" not in (
        settings.database_url or ""
    ):
        raise RuntimeError("Refusing live validation outside its isolated test namespace")
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY_REQUIRED; no simulated response is available")
    OUT.mkdir(parents=True, exist_ok=True)
    RESULT.update(
        {
            "model": settings.openai_model,
            "embedding_model": settings.embedding_model,
            "collection": vectors.collection(),
            "isolation": "Disposable PostgreSQL :55441; dedicated Qdrant collection; "
            "separate source storage",
        }
    )
    with session_factory()() as db:
        for username, role in [
            ("live-officer", "Quality Officer"),
            ("live-manager", "Quality Manager"),
            ("live-admin", "Admin"),
        ]:
            db.add(User(username=username, role=role, password_hash=hash_password(PASSWORD)))
        db.commit()
    # APP_ENV=test retains Secure cookies. Use HTTPS clients rather than weakening cookies.
    with (
        TestClient(app, base_url="https://testserver") as officer,
        TestClient(app, base_url="https://testserver") as manager,
        TestClient(app, base_url="https://testserver") as admin,
    ):
        for client, username in [
            (officer, "live-officer"),
            (manager, "live-manager"),
            (admin, "live-admin"),
        ]:
            client.headers.update(
                {"Origin": "http://localhost:5173", "X-Requested-With": "Apcotex"}
            )
            login(client, username)
        history = approved_history(officer, manager, "Taloja")
        other_plant = approved_history(officer, manager, "Valia")
        case = CaseData(
            **json.loads((FIXTURE / "registration.json").read_text(encoding="utf-8"))
        ).model_dump()
        case = success(officer.post("/api/v1/complaints", json=case), 201)
        case["files"] = [upload(officer, "SYNTHETIC-P8815-Complaint.xlsx")]
        evidence_names = [
            "SYN-VER-01-controlled-trials.txt",
            "SYN-QC-complaint.csv",
            "SYN-QC-reference.csv",
            "SYN-RECIPE-01.csv",
        ]
        case["evidence"] = [
            {
                **upload(officer, name),
                "kind": "Verified fact",
                "reviewed": True,
                "finding": "SYNTHETIC verified within test fixture only. "
                "Original observations reviewed, not real customer data. "
                + (
                    "Controlled crossover changes only dry binder dose; "
                    "both batches fail at 6 and pass at 12."
                    if i == 0
                    else "See original source rows; comparable sampling and "
                    "test conditions documented."
                ),
            }
            for i, name in enumerate(evidence_names)
        ]
        emails = success(
            officer.post(
                "/api/v1/communications/import?plant=Taloja",
                files=[
                    (
                        "files",
                        (
                            f"SYN-email-{i:02}.eml",
                            (FIXTURE / f"SYN-email-{i:02}.eml").read_bytes(),
                            "message/rfc822",
                        ),
                    )
                    for i in (1, 2)
                ],
            )
        )
        check("two_original_emails_imported", all(e["status"] == "imported" for e in emails))
        for email in emails:
            success(
                officer.put(
                    "/api/v1/communications/" + email["message"]["id"],
                    json={
                        "reviewed": True,
                        "customer": case["customer"],
                        "product": case["product"],
                        "batch": case["batch"],
                    },
                )
            )
        case["emailIds"] = [e["message"]["id"] for e in emails]
        case["summaryReviewed"] = True
        drain()
        case = update(officer, case)
        base = "/api/v1/complaints/" + case["id"]
        compare = success(
            officer.post(
                base + "/compare/automatic",
                json={
                    "expected_version": case["version"],
                    "complaint_source": case["evidence"][1]["id"],
                    "reference_source": case["evidence"][2]["id"],
                },
            )
        )
        RESULT["comparison"] = compare
        check(
            "all_six_numeric_qc_parameters_listed",
            len(
                [
                    r
                    for r in compare["rows"]
                    if r["difference"] is not None
                    and r.get("complaint", {}).get("mean") is not None
                ]
            )
            == 6,
        )
        case = snapshot(case["id"])[0]
        hits = success(officer.post(base + "/retrieve", json={}))
        check(
            "approved_relevant_history_retrieved",
            any(h["complaint_id"] == history["id"] for h in hits),
        )
        check(
            "other_plant_history_excluded",
            all(h["complaint_id"] != other_plant["id"] and h["plant"] == "Taloja" for h in hits),
        )
        check(
            "retrieved_sources_traceable",
            all(h["source_refs"] and h["source_refs"][0].get("sha256") for h in hits),
        )
        check(
            "officer_cannot_approve",
            officer.post(
                base + "/review", json={"expected_version": case["version"], "action": "approve"}
            ).status_code
            == 403,
        )
        check(
            "manager_cannot_generate",
            manager.post(
                base + "/generate/rca", json={"expected_version": case["version"]}
            ).status_code
            == 403,
        )
        check(
            "admin_cannot_generate",
            admin.post(
                base + "/generate/rca", json={"expected_version": case["version"]}
            ).status_code
            == 403,
        )
        print(
            "Historical retrieval, traceability, plant filters and RBAC passed; "
            "calling real OpenAI RCA.",
            flush=True,
        )
        generated = success(
            officer.post(base + "/generate/rca", json={"expected_version": case["version"]})
        )
        case = generated["complaint"]
        with session_factory()() as db:
            run = db.get(Generation, generated["run_id"])
            RESULT["runs"].append(
                {
                    "task": run.task,
                    "model": run.model,
                    "run_id": run.id,
                    "usage": run.usage,
                    "context_hash": run.context_hash,
                    "context": run.context,
                    "result": run.result,
                }
            )
            check(
                "rca_raw_conclusions_persisted_exactly",
                run.result["occurrence"] == case["occurrence"]
                and run.result["escape"] == case["escape"],
            )
            check(
                "rca_assessment_persisted_exactly",
                run.result["assessment"] == case["rcaAssessment"],
            )
            context = run.context
            check(
                "reviewed_context_contains_all_evidence",
                len(context["evidence"]) == 5 and len(context["emails"]) == 2,
            )
            check("controlled_trial_results_reached_model", "338, 342, 340" in json.dumps(context))
            check(
                "deterministic_comparisons_reached_model",
                len(context["numerical_findings"][0]["rows"]) >= 6,
            )
            check(
                "history_reached_model",
                any(h["complaint_id"] == history["id"] for h in context["historical_analogies"]),
            )
        check(
            "generated_causes_not_auto_validated",
            all(c["status"] == "Hypothesis" for c in case["causes"]),
        )
        explanation = (case["occurrence"] + " " + case["rcaAssessment"]["probable_cause"]).lower()
        check(
            "meaningful_evidence_supported_explanation",
            ("binder" in explanation or "recipe" in explanation)
            and case["rcaAssessment"]["status"] == "Probable cause identified",
        )
        check(
            "draft_rca_not_indexed", not snapshot(case["id"])[1] and snapshot(case["id"])[2] is None
        )
        # Simulated human review is explicit; the LLM never validates a cause.
        supporting_id = case["evidence"][0]["id"]
        candidate = next(
            c
            for c in case["causes"]
            if any(w in c["description"].lower() for w in ("recipe", "binder", "dose"))
        )
        candidate["status"] = "Validated"
        candidate["evidence"] += (
            "; SYNTHETIC OFFICER REVIEW: SYN-VER-01 crossover and recipe record reviewed; "
            f"{supporting_id}."
        )
        case["occurrence"] += (
            " SYNTHETIC OFFICER REVIEW: controlled bench evidence supports the recipe-basis "
            "error; full production confirmation is still planned."
        )
        reviewed_occurrence = case["occurrence"]
        case = update(officer, case)
        print(
            "Real RCA passed; calling real OpenAI CAPA with the officer-reviewed RCA.", flush=True
        )
        generated = success(
            officer.post(
                base + "/generate/capa",
                json={"expected_version": case["version"], "cause_id": candidate["id"]},
            )
        )
        case = generated["complaint"]
        with session_factory()() as db:
            run = db.get(Generation, generated["run_id"])
            RESULT["runs"].append(
                {
                    "task": run.task,
                    "model": run.model,
                    "run_id": run.id,
                    "usage": run.usage,
                    "context_hash": run.context_hash,
                    "context": run.context,
                    "result": run.result,
                }
            )
            check(
                "capa_uses_current_reviewed_rca",
                run.context["complaint"]["occurrence"] == reviewed_occurrence,
            )
            check(
                "capa_uses_reviewed_cause",
                any(
                    c["status"] == "Validated" and supporting_id in c["evidence"]
                    for c in run.context["complaint"]["causes"]
                ),
            )
        check(
            "capa_actions_link_to_current_causes",
            all(a["causeId"] == candidate["id"] for a in case["actions"]),
        )
        check("capa_not_automatically_implemented", all(not a["verified"] for a in case["actions"]))
        # Fill any proposals requiring human assignment; record this explicitly in results.
        RESULT["human_completed_action_fields"] = []
        for action in case["actions"]:
            if not action["owner"] or not action["due"]:
                RESULT["human_completed_action_fields"].append(action["id"])
                action["owner"] = action["owner"] or "SYN Quality Manager"
                action["due"] = action["due"] or "2026-12-07"
        case["status"] = "Awaiting approval"
        case = update(officer, case)
        check("submitted_case_not_eligible", not snapshot(case["id"])[1])
        case = review(manager, case, "approve")
        drain()
        check(
            "combined_manager_approval_indexes_case",
            snapshot(case["id"])[1] and snapshot(case["id"])[2] == case["version"],
        )
        check(
            "closure_blocked_without_effectiveness",
            manager.post(
                base + "/review", json={"expected_version": case["version"], "action": "close"}
            ).status_code
            == 422,
        )
        for action in case["actions"]:
            action.update(
                verified=True,
                proof="SYNTHETIC future-state exercise: corrected recipe and signed independent "
                "check SYN-IMP-01; not a real completed action.",
            )
        case["supplies"] = [
            {
                "reference": f"SYN-SUP-{i} simulated 2026-12-{day}",
                "result": "Satisfactory",
                "evidence": "SYNTHETIC future-state exercise: 12 dry parts independently checked; "
                "bond 338/342/340 N/m, no dusting. Not an actual supply.",
            }
            for i, day in enumerate(("08", "10", "12"), 1)
        ]
        case["feedback"] = (
            "SYNTHETIC future-state feedback: customer accepts controlled recipe and reports "
            "no recurrence. Not actual customer feedback."
        )
        case = update(officer, case)
        case = review(manager, case, "close")
        drain()
        check(
            "three_supplies_allow_manager_closure",
            case["status"] == "Closed" and snapshot(case["id"])[1],
        )
        (OUT / "closed-case.json").write_text(
            json.dumps(case, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        pdf = manager.get(base + "/report.pdf")
        check("report_exported", pdf.status_code == 200 and pdf.content.startswith(b"%PDF"))
        (OUT / "SYNTHETIC-live-RCA-CAPA-report.pdf").write_bytes(pdf.content)
        with session_factory()() as db:
            hits = vectors.retrieve(
                db, "P 8815 paper coating binder recipe application failure", "Taloja"
            )
            check(
                "closed_case_retrievable_with_sources",
                any(h["complaint_id"] == case["id"] and h["source_refs"] for h in hits),
            )
            check(
                "only_approved_cases_indexed",
                all(
                    db.get(Complaint, h["complaint_id"]).data["status"] in ("Approved", "Closed")
                    for h in hits
                ),
            )
            RESULT["retrieved_after_closure"] = hits
            RESULT["source_checksums"] = [
                {"id": s.id, "name": s.name, "sha256": s.sha256}
                for s in db.scalars(select(SourceFile))
            ]
        case = review(manager, case, "reopen")
        with session_factory()() as db:
            check(
                "reopening_immediately_revokes_retrieval",
                all(
                    h["complaint_id"] != case["id"]
                    for h in vectors.retrieve(db, "P 8815 binder recipe", "Taloja")
                ),
            )
        drain()
        # Report/final snapshot is the closed version; reopen above only tests revocation.
        RESULT["final_case"] = json.loads((OUT / "closed-case.json").read_text(encoding="utf-8"))
        RESULT["status"] = "passed"


if __name__ == "__main__":
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    try:
        scenario()
    except Exception as error:
        RESULT["status"] = "failed"
        message = str(error).replace(PASSWORD, "[REDACTED]")
        if settings.openai_api_key:
            message = message.replace(settings.openai_api_key, "[REDACTED]")
        RESULT["failure"] = {"type": type(error).__name__, "message": message[:1000]}
        print(f"Live validation failed: {type(error).__name__}: {message[:1000]}", flush=True)
    finally:
        OUT.mkdir(parents=True, exist_ok=True)
        RESULT["finished_utc"] = datetime.now(timezone.utc).isoformat()
        (OUT / "test-results.json").write_text(
            json.dumps(RESULT, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(
            f"Live validation {RESULT['status']}: "
            f"{sum(RESULT['checks'].values())}/{len(RESULT['checks'])} checks passed.",
            flush=True,
        )
    raise SystemExit(0 if RESULT["status"] == "passed" else 1)
