from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Plant = Literal["Valia", "Taloja"]


class FileRef(BaseModel):
    id: str
    name: str
    size: int = 0


class Evidence(FileRef):
    finding: str = ""
    kind: Literal[
        "Customer claim",
        "Company response",
        "Verified fact",
        "Calculated finding",
        "Historical evidence",
        "Hypothesis",
    ] = "Customer claim"
    reviewed: bool = False


class Cause(BaseModel):
    id: str
    description: str
    outflow: str = ""
    evidence: str = ""
    status: Literal["Hypothesis", "Validated", "Eliminated"] = "Hypothesis"


class Action(BaseModel):
    id: str
    included: bool = True
    description: str
    causeId: str
    owner: str = ""
    due: str = ""
    verified: bool = False
    proof: str = ""
    implementationFiles: list[FileRef] = Field(default_factory=list)


class Supply(BaseModel):
    reference: str = ""
    result: Literal["Pending", "Satisfactory", "Unsatisfactory"] = "Pending"
    evidence: str = ""
    evidenceFiles: list[FileRef] = Field(default_factory=list)


class RcaAssessment(BaseModel):
    status: Literal[
        "Probable cause identified", "Multiple hypotheses remain", "Insufficient evidence"
    ]
    probable_cause: str = Field(min_length=1)
    supporting_findings: list[str]
    evidence_refs: list[str]
    confidence: Literal["Low", "Medium", "High"]
    confidence_basis: str = Field(min_length=1)
    missing_evidence: list[str]


class CaseData(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    customer: str = Field(min_length=1, max_length=500)
    product: str = Field(min_length=1, max_length=500)
    date: str
    site: Plant
    batch: str = ""
    quantity: str = ""
    receivedBy: str = ""
    category: str = "Unclassified"
    severity: Literal["Low", "Medium", "High", "Critical"] = "Medium"
    statement: str = Field(min_length=1, max_length=20000)
    other: str = ""
    status: Literal["Investigation", "Awaiting approval", "Returned", "Approved", "Closed"] = (
        "Investigation"
    )
    owner: str = "Quality Officer"
    notes: str = ""
    summaryReviewed: bool = False
    files: list[FileRef] = Field(default_factory=list)
    emailIds: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    requests: list[dict] = Field(default_factory=list)
    causes: list[Cause] = Field(default_factory=list)
    whys: list[str] = Field(default_factory=lambda: [""] * 5)
    occurrence: str = ""
    escape: str = ""
    actions: list[Action] = Field(default_factory=list)
    preventive: str = ""
    effectiveness: str = ""
    supplies: list[Supply] = Field(default_factory=lambda: [Supply() for _ in range(3)])
    feedback: str = ""
    reviewComment: str = ""
    revision: int = 1
    approvedRevision: int | None = None
    approvedAt: str | None = None
    closedAt: str | None = None
    activity: list[dict] = Field(default_factory=list)
    sourceRefs: list[dict] = Field(default_factory=list)
    legacyStatus: str = ""
    conflicts: list[dict] = Field(default_factory=list)
    generationRefs: list[str] = Field(default_factory=list)
    numericFindings: list[dict] = Field(default_factory=list)
    approvedCommunicationContext: str = ""
    rcaAssessment: RcaAssessment | None = None
    version: int = 1


class UpdateCase(BaseModel):
    expected_version: int
    data: CaseData


class ReviewDecision(BaseModel):
    expected_version: int
    action: Literal["approve", "return", "close", "reopen", "validate_history"]
    comment: str = ""
    attest: bool = False
    chosen_source_id: str | None = None


class GeneratedCause(BaseModel):
    group: str
    description: str
    outflow: str
    evidence_refs: list[str]
    verification_test: str


class RcaOutput(BaseModel):
    analysis: str
    preliminary: str
    causes: list[GeneratedCause] = Field(min_length=1, max_length=12)
    whys: list[str] = Field(min_length=5, max_length=5)
    occurrence: str
    escape: str
    recommendations: list[str]
    assessment: RcaAssessment


class GeneratedAction(BaseModel):
    description: str
    owner: str
    due: str


class CapaOutput(BaseModel):
    actions: list[GeneratedAction] = Field(min_length=1, max_length=20)
    preventive: str
    effectiveness: str


class NumericComparison(BaseModel):
    complaint_source: str
    reference_source: str
    sheet: str
    reference_sheet: str
    column: int = Field(ge=0)
    start_row: int = Field(ge=1)
    end_row: int = Field(ge=1)
    unit: str = Field(min_length=1, max_length=50)


class AutomaticComparison(BaseModel):
    expected_version: int
    complaint_source: str
    reference_source: str
    complaint_batch: str = Field(default="", max_length=500)
    reference_batch: str = Field(default="", max_length=500)
