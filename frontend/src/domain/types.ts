export type Role = 'Quality Officer' | 'Quality Manager' | 'Admin';
export type CaseStatus = 'Investigation' | 'Awaiting approval' | 'Returned' | 'Approved' | 'Closed';
export type EvidenceKind =
  | 'Customer claim'
  | 'Company response'
  | 'Verified fact'
  | 'Calculated finding'
  | 'Historical evidence'
  | 'Hypothesis';
export interface FileRecord {
  id: string;
  name: string;
  size: number;
}
export interface Evidence extends FileRecord {
  finding: string;
  kind: EvidenceKind;
  reviewed: boolean;
}
export interface Cause {
  id: string;
  description: string;
  outflow: string;
  evidence: string;
  status: 'Hypothesis' | 'Validated' | 'Eliminated';
}
export interface Action {
  id: string;
  included?: boolean;
  description: string;
  causeId: string;
  owner: string;
  due: string;
  verified: boolean;
  proof: string;
  implementationFiles?: FileRecord[];
}
export interface Supply {
  reference: string;
  result: 'Pending' | 'Satisfactory' | 'Unsatisfactory';
  evidence: string;
  evidenceFiles?: FileRecord[];
}
export interface Activity {
  at: string;
  actor: string;
  text: string;
}
export interface InformationRequest {
  id: string;
  text: string;
  owner: string;
  status: 'Open' | 'Received' | 'Verified' | 'Not applicable';
}
export interface Complaint {
  rcaAssessment?: {
    status: 'Probable cause identified' | 'Multiple hypotheses remain' | 'Insufficient evidence';
    probable_cause: string;
    supporting_findings: string[];
    evidence_refs: string[];
    confidence: 'Low' | 'Medium' | 'High';
    confidence_basis: string;
    missing_evidence: string[];
  } | null;
  version?: number;
  sourceRefs?: { id: string; name: string; sha256: string; sheet?: string; row?: number }[];
  legacyStatus?: string;
  conflicts?: unknown[];
  generationRefs?: string[];
  numericFindings?: unknown[];
  approvedCommunicationContext?: string;
  id: string;
  customer: string;
  product: string;
  date: string;
  batch: string;
  quantity: string;
  receivedBy: string;
  site: string;
  category: string;
  severity: 'Low' | 'Medium' | 'High' | 'Critical';
  statement: string;
  other: string;
  status: CaseStatus;
  owner: string;
  notes: string;
  summaryReviewed: boolean;
  files: FileRecord[];
  emailIds: string[];
  evidence: Evidence[];
  requests: InformationRequest[];
  causes: Cause[];
  whys: string[];
  occurrence: string;
  escape: string;
  actions: Action[];
  preventive: string;
  effectiveness: string;
  supplies: Supply[];
  feedback: string;
  reviewComment: string;
  revision: number;
  approvedRevision?: number;
  approvedAt?: string;
  closedAt?: string;
  activity: Activity[];
}
export interface EmailMessage {
  plant?: string;
  id: string;
  messageId: string;
  hash: string;
  inReplyTo: string;
  references: string;
  subject: string;
  from: string;
  to: string;
  cc: string;
  date: string;
  body: string;
  customer: string;
  order: string;
  product: string;
  batch: string;
  reviewed: boolean;
  original: FileRecord;
  attachments: FileRecord[];
}
export interface WorkspaceData {
  version: 1;
  complaints: Complaint[];
  emails: EmailMessage[];
  settings: { provider: string; model: string };
}
