"""Durable PostgreSQL jobs with row leases, restart recovery and bounded retries."""

import argparse
import logging
import os
import sys
from datetime import timedelta
from threading import Event, Thread

from sqlalchemy import and_, or_, select

from app.db.session import session_factory
from app.modules.cases.models import Complaint, Job, SourceFile, now
from app.modules.knowledge.ingestion import ingest_file
from app.modules.knowledge.llm import ProviderUnavailable
from app.modules.knowledge.parsers import parse_document
from app.modules.knowledge.storage import file_path
from app.modules.knowledge.vectors import index_case, retract

log = logging.getLogger("apcotex.worker")


def run_one():
    with session_factory()() as db:
        job = db.scalar(
            select(Job)
            .where(
                or_(
                    and_(Job.status == "queued", Job.available_at <= now()),
                    and_(Job.status == "running", Job.lease_until < now()),
                )
            )
            .order_by(Job.available_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if not job:
            return False
        job.status = "running"
        job.attempts += 1
        job.lease_until = now() + timedelta(minutes=10)
        job_id = job.id
        db.commit()
    with session_factory()() as db:
        job = db.get(Job, job_id)
        try:
            if job.kind in ("ingest", "parse"):
                source = db.get(SourceFile, job.target_id)
                if job.kind == "ingest":
                    result = ingest_file(db, source)
                else:
                    source.parsed = parse_document(
                        source.name, file_path(source.sha256).read_bytes()
                    )
                    source.parse_status = (
                        "review_required" if source.parsed["warnings"] else "parsed"
                    )
                    db.commit()
                    result = {"warnings": source.parsed["warnings"]}
            elif job.kind == "index":
                case = db.get(Complaint, job.target_id)
                result = (
                    index_case(db, case)
                    if case and job.details.get("version") == case.version
                    else {"skipped": "SUPERSEDED_VERSION_OR_MISSING_CASE"}
                )
            elif job.kind == "retract":
                case = db.get(Complaint, job.target_id)
                if not case or not case.eligible:
                    retract(job.target_id)
                result = {"retraction_checked": True}
            else:
                raise ValueError("UNKNOWN_JOB_KIND")
            job = db.get(Job, job_id)
            job.details = result
            job.status = "succeeded"
            job.error_code = None
        except Exception as error:
            db.rollback()
            job = db.get(Job, job_id)
            job.error_code = (
                str(error) if isinstance(error, ProviderUnavailable) else type(error).__name__
            )
            job.status = (
                "blocked"
                if isinstance(error, ProviderUnavailable)
                else "failed"
                if job.attempts >= 3
                else "queued"
            )
            job.available_at = now() + timedelta(seconds=30 * job.attempts)
            log.warning("job_failed id=%s kind=%s code=%s", job.id, job.kind, job.error_code)
        job.lease_until = None
        db.commit()
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--drain", action="store_true")
    parser.add_argument("--exit-on-stdin-close", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    stop = Event()
    if args.exit_on_stdin_close:
        # The API holds the write end. EOF also stops polling if the API exits unexpectedly.
        def watch_parent():
            try:
                os.read(sys.stdin.fileno(), 1)
            finally:
                stop.set()

        Thread(target=watch_parent, daemon=True).start()
    while not stop.is_set():
        worked = run_one()
        if not worked:
            if args.drain:
                break
            stop.wait(3)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
