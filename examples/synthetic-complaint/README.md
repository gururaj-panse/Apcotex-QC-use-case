# Synthetic OpenAI test complaint

Every name, limit and observation in this pack is fictional. This is a test-input
pack and expected-behavior guide, not a real complaint or captured model response.
Keep this case unapproved in the current business database so it cannot enter trusted
historical retrieval. Approval/indexing exercises belong in a disposable test database.

## 1. Configure the key

Open `backend/.env` and paste your key after `OPENAI_API_KEY=`. The file is gitignored.
Never paste it into frontend environment files, Admin Settings, screenshots or chat.

```dotenv
OPENAI_API_KEY=YOUR_REAL_KEY_HERE
OPENAI_MODEL=gpt-6-luna
OPENAI_REASONING_EFFORT=low
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536
```

Restart the API and worker after saving. Their environment settings are read at startup.
Use README's run commands; the frontend stays at http://127.0.0.1:5173/login.
An OpenAI-specific model override in Admin Settings takes precedence over OPENAI_MODEL.
An old Gemini override is ignored. The key must have access to both selected models
and available API usage/billing. No live OpenAI execution has been verified yet.

## 2. Register as Quality Officer

| Field                   | Value                     |
| ----------------------- | ------------------------- |
| Customer                | Demo Coatings - TEST ONLY |
| Product / material      | DEMO LATEX A (fictional)  |
| Plant                   | Taloja                    |
| Complaint received date | 2026-12-01                |
| Batch / lot             | DEMO-T-001                |
| Affected quantity       | 1000 kg                   |
| Category                | Viscosity                 |
| Severity                | Medium                    |

Paste this complaint statement:

> SYNTHETIC TEST ONLY. Three drums from batch DEMO-T-001 appeared thicker than normal
> when opened. The customer reports poor flow during application and has stopped using
> the remaining material. Affected shipment quantity: 1000 kg. Root cause is unknown.

Attach `complaint.pdf` below the form, then click **Register & investigate**.
The PDF is preserved/parsed; fields must currently be entered and confirmed manually.

## 3. Import the email

Upload `customer-complaint.eml` on the next screen. Review the extracted information,
set the customer/product/batch associations to the values above, and mark it reviewed.
Continue to the investigation. Re-uploading this exact EML should report a duplicate.

## 4. Upload and review the evidence

On Evidence, upload all three files:

- `investigation-evidence.txt`: classify as Company response; findings describe source-reported
  temperature/release observations and the missing verification records. Mark reviewed.
- `complaint-qc.csv`: simulated complaint-batch readings 700, 720 and 740 mPa.s.
- `reference-qc.csv`: simulated reference readings 480, 500 and 520 mPa.s.

For the two CSVs, record those exact findings, classify as Verified fact **within this
fictional exercise only**, and mark reviewed. These labels verify the supplied test
observations, not a cause. Wait for the worker to parse each CSV; retry the comparison after parsing completes if necessary.

## 5. Run the numerical comparison

Use **Automatic batch / QC comparison**. Choose `complaint-qc.csv` as the Complaint
batch file and `reference-qc.csv` as the Reference batch file, then click **Compare all
parameters**. No sheet, row, column or unit entry is required. The table includes Viscosity
and Temperature; identifiers/dataset labels are excluded. Wait for background parsing if
requested. Exact expected viscosity arithmetic:

| Result                     | Expected value |
| -------------------------- | -------------- |
| Complaint mean             | 720            |
| Reference mean             | 500            |
| Difference                 | +220           |
| Percentage difference      | +44%           |
| Valid count in each source | 3              |
| Missing rows               | None           |

These checks are deterministic and do not require an LLM.

## 6. Generate and assess RCA

Return to Overview and mark the complaint summary reviewed. In RCA Workbench, click
**Run RCA with LLM**. Check the structured fields and source references.

Reasonable expected content (wording will vary):

- The reported thickening is supported by the simulated current readings; mean viscosity
  is 44% above the reference mean and above the fictional 450-550 mPa.s demo range.
- A source-reported 44 deg C hold exceeds the fictional 35 deg C hold limit and is a
  plausible investigation lead. No controlled experiment establishes it as the cause.
- A possible escape/outflow gap is release-test coverage after the hold: the supplied
  release reading predates it, and no later record was supplied. The model must not claim
  that no later test actually occurred merely because the record is absent.
- Recommendations include sensor/calibration verification, repeat QC under matched
  conditions, review of hold/alarm records and collection of storage/transport information.
- Five Whys should be a draft chain with gaps made explicit. Causes remain Hypothesis.

Failure indicators: invented historical complaint IDs, fabricated tests or customer
acceptance, a definite chemical mechanism without evidence, an automatically Validated
cause, or a claimed confirmed root cause from these inputs alone.

No historical matches is a valid outcome while imported history remains unvalidated.
The model should then work from current evidence and disclose that no history was retrieved.

## 7. Generate CAPA

Review/edit the RCA, then open CAPA and click **Generate CAPA**. This makes a separate
OpenAI call. Expected proposals include containment, verification/retesting, review
of post-hold release controls and improvements conditional on the verified cause.
Actions should link to the current cause IDs. Owners are proposals and missing dates
remain blank for confirmation. No action should be marked implemented or verified.

Effectiveness can propose three documented satisfactory supplies against the fictional
demo limits. Do not mark supplies satisfactory without simulated records in an isolated
test environment. Do not approve this synthetic case in the current business database.

## Scope of the expected output

This guide is an acceptance checklist, not a guaranteed exact model answer. The model
may offer different evidence-consistent hypotheses. Live quality, model access and
usage will be assessed after the key is configured. No test case was automatically
inserted, approved or indexed by generating this pack.

Regenerate the five inputs from the project root with:

```powershell
backend/.venv-local/Scripts/python.exe backend/scripts/create_demo_pack.py
```
