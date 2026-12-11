"""Explicit local history test approval; preserves originals and a reversible audit snapshot.

Run from backend with --apply. Restore with --restore ../artifacts/<snapshot>.json.
This maintenance operation records user authorization, not a fictional manager review.
Normal API approval/RBAC and historical validation requirements remain unchanged.
"""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from sqlalchemy import select

from app.core.config import settings
from app.db.session import session_factory
from app.modules.cases.models import Complaint, now
from app.modules.cases.workflow import record_change
from app.modules.knowledge.vectors import TEST_APPROVAL_MARKER

ROOT = Path(__file__).resolve().parents[2]
ACTOR = "User-authorized local retrieval test"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--apply", action="store_true")
    action.add_argument("--restore", type=Path)
    args = parser.parse_args()
    if settings.app_env != "development":
        parser.error("This test-only maintenance command requires APP_ENV=development")
    with session_factory()() as db:
        if args.restore:
            snapshot = json.loads(args.restore.read_text(encoding="utf-8"))
            restored, skipped = 0, 0
            for item in snapshot["cases"]:
                case = db.get(Complaint, item["id"])
                if (
                    not case
                    or case.version != item["version"] + 1
                    or not case.data.get("reviewComment", "").startswith(TEST_APPROVAL_MARKER)
                ):
                    skipped += 1
                    continue
                record_change(
                    db,
                    case,
                    item["data"],
                    ACTOR,
                    "Retrieval test approval reverted to saved state",
                    item["eligible"],
                )
                restored += 1
            print(
                f"Restored {restored}; skipped {skipped} changed/missing cases. "
                "Worker will retract/reindex."
            )
            return
        cases = [
            c
            for c in db.scalars(select(Complaint).where(Complaint.historical.is_(True)))
            if not c.data.get("importExcludedReason") and not c.eligible
        ]
        if not cases:
            print("No unapproved active imported history to update.")
            return
        folder = ROOT / "artifacts"
        folder.mkdir(exist_ok=True)
        stamp = now().strftime("%Y%m%dT%H%M%S%fZ")
        target = folder / f"history-test-approval-backup-{stamp}.json"
        target.write_text(
            json.dumps(
                {
                    "purpose": "User-authorized retrieval test; not technical validation",
                    "cases": [
                        {
                            "id": c.id,
                            "version": c.version,
                            "data": deepcopy(c.data),
                            "eligible": c.eligible,
                        }
                        for c in cases
                    ],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        for case in cases:
            data = deepcopy(case.data)
            data.update(
                status="Approved",
                approvedAt=now().isoformat(),
                approvedRevision=data["revision"],
                reviewComment=TEST_APPROVAL_MARKER + " User authorized initial imported records "
                "for local RAG testing. Original source status, RCA hypotheses and conflicts "
                "are preserved; no independent technical validation is claimed.",
            )
            record_change(
                db,
                case,
                data,
                ACTOR,
                "User-authorized test approval of imported history; indexing queued",
                True,
            )
        print(f"Approved for retrieval testing: {len(cases)} imported records; indexing queued.")
        print("Reversible snapshot: " + str(target.relative_to(ROOT)))


if __name__ == "__main__":
    main()
