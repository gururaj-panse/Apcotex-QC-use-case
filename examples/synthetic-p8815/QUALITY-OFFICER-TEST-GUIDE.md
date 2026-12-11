# P-8815 synthetic complaint: Quality Officer test guide

Everything in this pack is **SYNTHETIC / TEST ONLY**. Names, batches, recipes, tests,
acceptance criteria, responsibilities and dates are invented. They are not actual customer
records or approved Apcotex specifications. Keep the synthetic labels in every export.

The primary layout reference is `Taloja plant Data/P-8815 data/P 8815 complaint data for
AI Updated.xlsx`. The seven original sheet layouts/field groups are retained, with an
additional verification sheet. The DCS sheets are explicitly labelled 12-minute extracts,
not full-day plant exports. Original source files were opened read-only and remain unchanged.
`provenance.json` records the primary source checksum. Related Taloja corrective-action PDFs
were reviewed for occurrence/outflow, Five Whys, action ownership and effectiveness structure.

## Before starting

Run PostgreSQL, Qdrant, FastAPI, the background worker and the Vite frontend using the root
README. Configure the real key in `backend/.env` as `OPENAI_API_KEY`; the tested model is
`gpt-6-luna`, low reasoning, with `text-embedding-3-small` embeddings. Restart FastAPI and the
worker after configuration/code changes. Never paste the key into a complaint or browser form.

Sign in as **Quality Officer**. The manager uses a separate **Quality Manager** account for
combined approval and closure. Neither role may send customer emails under the current RBAC.

For a reproducible paid live test without adding synthetic history to the business database,
run from the repository root:

```powershell
backend/.venv-local/Scripts/python.exe backend/scripts/run_live_rca_validation.py --live
```

This requires the installed PostgreSQL binaries (or `POSTGRES_BIN`), free port 55441,
reachable Qdrant and a configured OpenAI key. It migrates a disposable database, creates random
temporary test accounts, runs the actual FastAPI routes/worker/OpenAI APIs, and uses a unique
Qdrant collection prefix. It does not overwrite real accounts or approve imported originals.
The database stops afterward; source storage stays under ignored `artifacts/live-rca-*`.
Synthetic vectors stay in their dedicated test collection. Results are saved in `live-results`.
No LLM or embedding response is mocked in this runner.

## 1. Register the complaint

Choose **Complaint Register → Register complaint**. Enter:

| Field | Exact input |
|---|---|
| Customer | SYNTHETIC Paperboard Trials Ltd |
| Product / material | APCOTEX P 8815 |
| Complaint received date | 2026-12-02 |
| Plant | Taloja |
| Batch / lot | SYN-P8815-261125-A |
| Affected quantity (kg) | 23000 |
| Received by | SYN Quality Officer |
| Category | Application performance |
| Severity | Medium |

Complaint statement:

```text
SYNTHETIC TEST ONLY: Customer paper-coating trial using APCOTEX P 8815, batch SYN-P8815-261125-A, gave weak dry-pick/bond performance and coating dusting. Customer requests joint testing and RCA/CAPA before using the remaining material. 23 MT supplied; 2 MT used in trial and 21 MT held. No personal injury reported.
```

Additional information:

```text
SYNTHETIC proposed action owners/dates supplied for planning: Customer Process Engineer correct recipe by 2026-12-04; Apcotex Technical Service repeat application trial by 2026-12-05; Quality Manager introduce recipe verification/change-control by 2026-12-07. Effectiveness: three subsequent supplies, recipe independently checked at 12 dry binder parts per 100 dry pigment, three replicate bond results each >=300 N/m; record customer feedback. These are fictional test criteria, not Apcotex specifications.
```

Under **Upload the original complaint**, upload `SYNTHETIC-P8815-Complaint.xlsx`.
Select the plant before uploading. Click **Register & investigate**. The UI creates its own
complaint ID; `registration.json` provides equivalent input for API testing.

**Current limitation:** upload preserves/parses documents but does not automatically populate
the registration fields. Enter and check the values above manually. Do not assume file upload
alone has registered an extracted complaint.

## 2. Import and associate communications

In the complaint's Customer communications screen, upload both:

- `SYN-email-01.eml`: 30 November trial planning question.
- `SYN-email-02.eml`: 2 December formal customer complaint.

These messages are before/at intake; no later correspondence is needed. Their Message-ID,
In-Reply-To and References headers establish the relationship. They use reserved `.invalid`
addresses and send no email. Review each message, set customer/product/batch to the values
above, leave order blank (none supplied), and check **I reviewed the message and its
associations**. Confirm both messages are linked to this complaint in Overview.

Expected: two chronological messages in the same thread, originals retained; importing the
same messages again reports duplicates rather than adding two more. Their statements remain
customer claims rather than verified technical facts.

## 3. Add and review investigation evidence

Open **Investigations → this case → Evidence**. Upload the four files below. Review the
actual contents before choosing **Verified fact** and checking the reviewed box. Here,
"verified" means internally consistent within this synthetic exercise only.

| File | Exact reviewed finding to enter |
|---|---|
| SYN-VER-01-controlled-trials.txt | SYNTHETIC reviewed observations: both batches fail at 6 dry binder parts and pass at 12 in matched three-replicate crossover trials. Recipe export used a wet-basis legacy value. Bench scope only; full production confirmation remains outstanding. |
| SYN-QC-complaint.csv | SYNTHETIC batch A dispatch/retain QC within the stated reference ranges; comparable method, sample identity and temperature reviewed. QC alone does not establish application suitability. |
| SYN-QC-reference.csv | SYNTHETIC reference batch B QC reviewed under matched conditions. A reference difference is not itself a root cause or specification failure. |
| SYN-RECIPE-01.csv | SYNTHETIC approved trial recipe requires 12 dry parts; actual recipe export supplies 6 dry parts. Independent dry/wet-basis review field is absent. |

The controlled-trial text contains the synthetic custody/transport observations, calibration
check, recipe audit, three replicates per condition and remaining limitations. Upload it even
though the workbook also contains a verification tab: it provides a compact complete record
without relying on excerpts from a large multi-sheet workbook. Original documents remain
available; context coverage records explicitly disclose omitted excerpts.

In **Structured batch / QC comparison**, select `SYN-QC-complaint.csv` and
`SYN-QC-reference.csv`, then run the automatic comparison. No row/column selection is needed.
The entire parameter union is listed, including metadata/categorical rows where applicable.

| Parameter | Complaint A | Reference B | Difference A − B |
|---|---:|---:|---:|
| pH at 25°C | 6.20 | 6.25 | −0.05 pH units; no relative % |
| NVM | 49.8% | 49.9% | −0.1 percentage points |
| Viscosity | 440 mPa.s | 480 mPa.s | −40 mPa.s (−8.33%) |
| Surface tension | 51.5 mN/m | 52.0 mN/m | −0.5 mN/m |
| VOC | 160 ppm | 155 ppm | +5 ppm |
| Particle size | 154 nm | 156 nm | −2 nm |

In **Summary**, check **I reviewed the complaint summary and its evidence gaps** and click
**Save summary**. Save reviewed findings using **Save evidence** before proceeding. Subsequent
RCA/CAPA/effectiveness edits do not reset the summary review; changed complaint details or
linked communications require a new review. Generation requires the saved summary review.

Investigator observations:

```text
SYNTHETIC exercise. Contain unused 21 MT and preserve sealed samples. Compare sample identity, methods and conditions before arithmetic. Use controlled recipe crossover evidence to distinguish batch effects from application setup. Do not infer a manufacturing defect merely because the customer trial failed. Full production repeat and three subsequent supplies are still required for effectiveness.
```

## 4. Retrieve history and run RCA

Open **RCA workbench**. Leave exact historical filters blank initially. Click **Retrieve
historical evidence**, then **Run RCA with LLM** once evidence and summary are reviewed.

Retrieval only returns eligible, approved, plant-matched records. An empty result is valid
when no historical case has been approved; it must not block analysis of current evidence.
The isolated runner creates approved synthetic Taloja/Valia history controls, verifies only
the Taloja analogy is returned, and keeps these out of the business knowledge collection.
Do not approve unresolved supplied originals just to obtain a retrieval hit.

Expected behaviour, **not exact LLM wording**:

- Generated assessment identifies a probable application recipe/binder-dose explanation.
  It shows supporting findings, source IDs, qualitative confidence and evidence gaps.
- Occurrence: copied wet/dry-basis recipe gives approximately 6 dry binder parts instead
  of the fictional specified 12; both batches fail at low dose and pass at the specified dose.
- Escape/outflow: independent application recipe verification was absent. Standard batch
  QC cannot by itself detect the customer's recipe setup. Do not invent an Apcotex release
  failure or claim an unrecorded test was never performed.
- Material alternatives: viscosity/NVM variation, transport/handling and measurement issues
  can be considered; they are less supported by these synthetic matched trials, not universally
  disproved by the fact that release QC passed.
- Confidence should explain the controlled crossover, traceable observations and bench-only
  limitation. It is qualitative model judgement, not a calibrated probability or approval.
- Every generated cause remains **Hypothesis** until an officer reviews and changes it.

Suggested Fishbone investigation branches (not six mandatory validated causes):

| Category | Expected investigation reasoning |
|---|---|
| Method | Recipe dry/wet basis and binder dose; primary supported lead |
| Man / People | Independent recipe check/training; avoid unsupported personal blame |
| Machine | Dosing configuration/recipe entry; do not invent hardware failure |
| Material | Paired QC and two-batch crossover; no demonstrated batch-specific defect |
| Measurement | Comparable conditioning, sample identity, instrument/reference check |
| Environment | Documented synthetic storage/transport; full production conditions still to verify |

The recorded live run generated one supported Method/application-recipe cause. The workbench
renders the causes actually returned; it does not fabricate six branches to fill the diagram.

Expected Five Whys reasoning:

1. Weak bond/dusting occurred in the customer trial, then was reproduced under low-dose conditions.
2. Effective dry binder dose was 6 instead of the fictional specified 12 parts.
3. The recipe used 12 wet parts at about 50% solids, confused with 12 dry parts.
4. A legacy recipe was copied without checking the dry/wet basis.
5. The supplied recipe record lacked an independent basis review/change-control check.

The model may organise occurrence and escape into a different five-step chain. Each link
must cite current evidence or be marked uncertain. Recommendations should include full
production confirmation, recipe audit/independent review and subsequent-supply monitoring.

Review the conclusions against `SYN-VER-01`. Record a review note and the actual uploaded
evidence ID in the relevant cause's evidence field. Mark only supported causes **Validated**;
keep alternatives as hypotheses or document their elimination. Do not turn every proposed
Fishbone branch into a validated cause. Click **Save RCA** before moving to CAPA; the existing
summary review remains valid.

## 5. Generate and review CAPA

Once the RCA has been reviewed, open **CAPA & actions → Generate CAPA**. This is a separate
real OpenAI call using the current saved RCA, cause IDs and evidence. It must not silently
approve or implement actions. Review owner/date proposals and cause links.

| Type | Expected action | Proposed responsible person/role | Target | Measurable verification |
|---|---|---|---|---|
| Containment | Hold unused 21 MT, preserve samples and recipe export | SYN Quality Officer | 2026-12-02 | Hold and sample records present |
| Corrective | Correct dry/wet recipe mapping to 12 dry binder parts | SYN Customer Process Engineer | 2026-12-04 | Signed configuration check and dry-basis calculation |
| Corrective / verification | Repeat witnessed application trial at corrected dose | SYN Apcotex Technical Service | 2026-12-05 | Each of 3 replicates ≥300 N/m; no visible dusting |
| Preventive | Independent recipe-basis check and controlled revision/training | SYN Quality Manager | 2026-12-07 | Checklist, revision and training evidence recorded |
| Effectiveness | Verify the next three supplies under controlled recipe conditions | SYN Quality Officer with customer process engineer | Three supplies | All 3 supplies satisfactory, 3 passing replicates each, no recurrence |

These are provided synthetic planning proposals, not commitments or actual names. The LLM
may produce a different number of well-supported actions. Fill any missing owner or due date
through human review. In **Preventive actions / horizontal deployment**, include review of
other copied application recipes without claiming that review has already happened.

Effectiveness criteria to use if the draft needs clarification:

```text
SYNTHETIC TEST ONLY: For each of three subsequent supplies, independently confirm 12 dry binder parts per 100 dry pigment, keep matched application conditions, record three bond-test replicates each >=300 N/m and no visible dusting. Record supply references, witnessed test evidence and customer feedback. Full production repeat must confirm bench transferability. These thresholds are fictional demonstration criteria.
```

## 6. Combined approval, implementation and effectiveness

Click **Save CAPA**, then **Submit RCA & CAPA for approval**. The officer cannot approve. Sign in as Quality
Manager → **Approvals** → case → **Combined review**. Review the evidence/package, check
the review declaration and click **Approve RCA & CAPA**, or return it with comments.

Approval establishes historical eligibility and queues asynchronous indexing. It does **not**
mean implementation/effectiveness is complete. Closure before implementation and three
satisfactory supplies must return a validation error.

For this exercise only, sign in as officer and enter the following clearly hypothetical
future-state records under **Effectiveness**. Never enter future supplies as actual outcomes.

For each implemented action, record:

```text
SYNTHETIC FUTURE-STATE EXERCISE: SYN-IMP-01 corrected recipe, signed independent basis check and witnessed application repeat supplied. This simulates completion for workflow testing; it is not a real completed action.
```

After checking the fictional supporting records, tick implementation verified. Then enter:

| Supply reference | Result | Verification evidence / observations |
|---|---|---|
| SYN-SUP-1 simulated 2026-12-08 | Satisfactory | SYNTHETIC future-state: 12 dry parts independently checked; bond 338/342/340 N/m; no dusting. Not an actual supply. |
| SYN-SUP-2 simulated 2026-12-10 | Satisfactory | SYNTHETIC future-state: 12 dry parts independently checked; bond 341/345/342 N/m; no dusting. Not an actual supply. |
| SYN-SUP-3 simulated 2026-12-12 | Satisfactory | SYNTHETIC future-state: 12 dry parts independently checked; bond 339/344/340 N/m; no dusting. Not an actual supply. |

Optional customer feedback:

```text
SYNTHETIC future-state feedback: corrected recipe accepted; no recurrence in the three simulated supplies. This is not actual customer feedback.
```

Customer-feedback mandatory status remains TBD; current closure checks do not require it.
Click **Save effectiveness**. The Quality Manager can now close the case from Combined review. An unsatisfactory/missing
supply or an unverified action must keep closure blocked. Reopening revokes eligibility
immediately, including protection against stale vectors pending worker deletion.

## 7. Export the report

Open **Report & history** and use the backend PDF export. Check:

- Synthetic label, complaint identity, product/batch, quantities and dates.
- Complaint/sample analysis and preliminary containment.
- Occurrence and outflow reasoning, Five Whys and reviewed cause assessments.
- Cause-linked corrective plan with responsible persons and target dates.
- Preventive actions, implementation evidence and three-supply effectiveness observations.
- Manager review identity, approval date/revision and activity history.
- Internal traceability annex: generated assessment/confidence/gaps, evidence IDs, findings
  and generation run IDs. Evidence originals and SHA-256/locators remain accessible through
  the case/source records and saved generation contexts.

The existing PDF does not embed every original attachment or a graphical Fishbone. The
workbench shows Fishbone branches; the PDF records the cause reasoning in text/tables.
Generated assessment stays labelled as an AI draft snapshot even after human conclusions
are edited. Verify the final conclusions and cause statuses, not just that snapshot.

See `live-results/test-results.json` for exact response context, generated wording, model/run
IDs, usage, comparison results and individual live checks. Expected behaviour above is stable;
the model's prose, number of hypotheses/actions and confidence wording can vary between runs.
