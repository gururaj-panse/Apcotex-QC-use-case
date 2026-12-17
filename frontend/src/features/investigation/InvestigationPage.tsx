import { useEffect, useRef, useState } from 'react';
import { Link, useBeforeUnload, useParams } from 'react-router-dom';
import { ChevronLeft, ChevronRight, CheckCircle2, Save } from 'lucide-react';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { Badge, PageHeader, Panel, StatusBadge } from '../../components/ui';
import {
  canEdit,
  canEditEffectiveness,
  isApproved,
  isHistoricalEligible,
  submissionErrors,
} from '../../domain/workflow';
import type { Complaint } from '../../domain/types';
import { complaintLabel } from '../../lib/format';
import { CaseOverview } from './CaseOverview';
import { EvidencePanel } from './EvidencePanel';
import { RcaPanel } from './RcaPanel';
import { CapaPanel } from './CapaPanel';
import { EffectivenessPanel } from './EffectivenessPanel';
import { ApprovalPanel } from '../approvals/ApprovalPanel';
import { OutlookReportDraft } from '../approvals/OutlookReportDraft';
import { SubmitForApproval } from '../approvals/SubmitForApproval';
import { CaseReport } from '../reports/CaseReport';
import { useAuth } from '../auth/AuthProvider';
import { NumericComparisonPanel } from './NumericComparisonPanel';
import { dateLabel } from '../../lib/format';
import type { HistoricalPlantScope } from '../../services/workspaceApi';
const tabs = [
  'Summary',
  'Evidence',
  'RCA workbench',
  'CAPA & actions',
  'Combined review',
  'Effectiveness',
  'Report & history',
];
export function InvestigationPage({ reviewOnly = false }: { reviewOnly?: boolean }) {
  const { id } = useParams();
  const { data, role, saveComplaint, notify } = useWorkspace();
  const { can } = useAuth();
  const canViewReport = can('reports');
  const [tab, setTab] = useState(reviewOnly ? 4 : 0);
  const sectionNavigation = useRef<HTMLElement>(null);
  const visibleTabs = tabs.filter((_label, i) => (reviewOnly ? i !== 1 : i !== 4));
  const nextSection = visibleTabs[visibleTabs.indexOf(tabs[tab]) + 1];
  const [draft, setDraft] = useState<Complaint | null>(null);
  const [saving, setSaving] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [historicalScope, setHistoricalScope] = useState<{
    id: string;
    plant: HistoricalPlantScope;
  }>();
  const dirty = draft?.id === id;
  const saved = data.complaints.find((x) => x.id === id);
  const c = dirty ? draft : saved;
  useBeforeUnload((event) => {
    if (dirty || saving || processing) {
      event.preventDefault();
      event.returnValue = '';
    }
  });
  useEffect(() => {
    if (!dirty && !saving && !processing) return;
    const guard = (event: MouseEvent) => {
      if (event.target instanceof Element && event.target.closest('a[href]')) {
        event.preventDefault();
        event.stopPropagation();
        notify(
          processing
            ? 'Wait for the current operation to finish.'
            : 'Save this section before leaving the complaint.',
        );
      }
    };
    document.addEventListener('click', guard, true);
    return () => document.removeEventListener('click', guard, true);
  }, [dirty, saving, processing, notify]);
  if (!c)
    return (
      <Panel title="Complaint not found">
        <Link to={reviewOnly ? '/approvals' : '/complaints'}>Return to complaint register</Link>
      </Panel>
    );
  const editable = canEdit(role, c);
  async function update(next: Complaint, event?: string) {
    setSaving(true);
    try {
      await saveComplaint(next, event, { optimistic: false });
    } catch (e) {
      notify((e as Error).message);
    } finally {
      setSaving(false);
    }
  }
  function updateDraft(next: Complaint) {
    setDraft(next);
    setSaveError('');
  }
  async function attachWorkbook(workbook: Complaint['evidence'][number]) {
    if (!saved) throw new Error('Save the complaint before uploading its workbook.');
    await saveComplaint({ ...saved, evidence: [...saved.evidence, workbook] }, undefined, {
      optimistic: false,
    });
    setDraft((current) =>
      current?.id === saved.id
        ? { ...current, evidence: [...current.evidence, workbook] }
        : current,
    );
  }
  async function removeWorkbook(sourceId: string) {
    if (!saved) throw new Error('The complaint is unavailable. Reload and try again.');
    await saveComplaint(
      {
        ...saved,
        evidence: saved.evidence.filter((file) => file.id !== sourceId),
      },
      undefined,
      { optimistic: false },
    );
    setDraft((current) =>
      current?.id === saved.id
        ? { ...current, evidence: current.evidence.filter((file) => file.id !== sourceId) }
        : current,
    );
  }
  async function resetEvidence() {
    if (!saved) throw new Error('The complaint is unavailable. Reload and try again.');
    await saveComplaint({ ...saved, evidence: [] }, undefined, { optimistic: false });
    setDraft((current) => (current?.id === saved.id ? { ...current, evidence: [] } : current));
  }
  async function saveSection(openSubmission = false) {
    if (saving || processing) return;
    if (!draft) {
      if (openSubmission) setTab(6);
      return;
    }
    const snapshot = draft;
    setSaving(true);
    setSaveError('');
    try {
      await saveComplaint(snapshot, undefined, { optimistic: false });
      setDraft((current) => (current === snapshot ? null : current));
      if (openSubmission) setTab(6);
    } catch (error) {
      setSaveError((error as Error).message);
    } finally {
      setSaving(false);
    }
  }
  const effectivenessEditable = !reviewOnly && canEditEffectiveness(role, c);
  const sectionEditable = tab === 5 ? effectivenessEditable : !reviewOnly && editable;
  const submissionReady = tab === 3 && sectionEditable && submissionErrors(c).length === 0;
  const outlookDraft = reviewOnly && isApproved(c) && <OutlookReportDraft c={c} key={c.id} />;
  return (
    <>
      <div className="no-print">
        <Link
          className="back-link"
          to={reviewOnly ? '/approvals' : '/complaints'}
          onClick={(event) => {
            if (dirty || saving) {
              event.preventDefault();
              notify('Save this section before leaving the complaint.');
            }
          }}
        >
          <ChevronLeft size={16} />
          {reviewOnly ? 'Back to approvals' : 'Complaint register'}
        </Link>
        <PageHeader
          eyebrow={`${complaintLabel(c)} · REVISION ${c.revision}`}
          title={c.customer}
          description={`${c.product} · ${c.category} · Assigned to ${c.owner}`}
          actions={<StatusBadge status={c.status} />}
        />
        <div className="case-milestones">
          <span>
            <CheckCircle2 size={17} />
            Registered
          </span>
          <span className={c.summaryReviewed ? 'complete' : ''}>
            Summary {c.summaryReviewed ? 'reviewed' : 'pending'}
          </span>
          <span className={isHistoricalEligible(c) ? 'complete' : ''}>
            RCA & CAPA {isHistoricalEligible(c) ? 'approved' : 'pending'}
          </span>
          <span className={c.status === 'Closed' ? 'complete' : ''}>
            Effectiveness {c.status === 'Closed' ? 'verified' : 'pending'}
          </span>
          <Badge tone={isHistoricalEligible(c) ? 'teal' : 'neutral'}>
            {isHistoricalEligible(c)
              ? 'Historical eligibility established'
              : 'Historical eligibility pending'}
          </Badge>
        </div>
        <nav ref={sectionNavigation} className="case-tabs" aria-label="Investigation sections">
          {visibleTabs.map((label) => (
            <button
              className={tab === tabs.indexOf(label) ? 'active' : ''}
              key={label}
              disabled={saving || processing || (dirty && tab !== tabs.indexOf(label))}
              onClick={() => setTab(tabs.indexOf(label))}
              aria-current={tab === tabs.indexOf(label) ? 'page' : undefined}
            >
              {label === 'Report & history' && !canViewReport ? 'Submission & history' : label}
              {label === 'Evidence' && <span>{c.evidence.length}</span>}
            </button>
          ))}
        </nav>
      </div>
      <fieldset className="investigation-section-editor" disabled={saving || processing}>
        {tab === 0 && (
          <CaseOverview c={c} update={updateDraft} editable={!reviewOnly && editable} />
        )}
        {tab === 1 && (
          <>
            <EvidencePanel
              c={c}
              update={updateDraft}
              attachWorkbook={attachWorkbook}
              removeWorkbook={removeWorkbook}
              resetEvidence={resetEvidence}
              editable={editable}
              onBusyChange={setProcessing}
            />
            <NumericComparisonPanel c={c} savedEvidence={saved?.evidence ?? []} />
          </>
        )}
        {tab === 2 && (
          <RcaPanel
            c={c}
            update={updateDraft}
            editable={editable}
            hasUnsavedChanges={dirty}
            onBusyChange={setProcessing}
            plantScope={historicalScope?.id === c.id ? historicalScope.plant : undefined}
            onPlantScopeChange={(plant) => setHistoricalScope({ id: c.id, plant })}
          />
        )}
        {tab === 3 && (
          <>
            <CapaPanel
              c={c}
              update={updateDraft}
              editable={editable}
              hasUnsavedChanges={dirty}
              onBusyChange={setProcessing}
            />
            {!reviewOnly && !dirty && <ApprovalPanel c={c} update={update} />}
          </>
        )}
        {tab === 4 && (
          <>
            <ApprovalPanel c={c} update={update} />
            {canViewReport && <CaseReport c={c} actions={outlookDraft} />}
          </>
        )}
        {tab === 5 && (
          <EffectivenessPanel
            c={c}
            update={updateDraft}
            editable={effectivenessEditable}
            onBusyChange={setProcessing}
          />
        )}
      </fieldset>
      {sectionEditable && [0, 1, 2, 3, 5].includes(tab) && (
        <div className="section-save-bar no-print">
          <div>
            <strong>
              {dirty
                ? 'Unsaved changes'
                : tab === 3
                  ? submissionReady
                    ? 'Ready for manager submission'
                    : 'CAPA draft saved'
                  : 'Section saved'}
            </strong>
            <p className="small muted">
              {dirty
                ? 'Save this section before switching tabs, running analysis or submitting the complaint.'
                : tab === 5
                  ? 'Saved verification results appear in the complaint report and in Approvals.'
                  : c.summaryReviewed
                    ? 'Your saved summary review remains valid during further investigation.'
                    : 'Confirm the complaint review in the Summary section before generating drafts.'}
            </p>
            {saveError && (
              <p className="error" role="alert">
                {saveError}
              </p>
            )}
          </div>
          <div className="button-row">
            <button
              className="button primary"
              disabled={!dirty || saving || processing}
              onClick={() => void saveSection()}
            >
              <Save size={17} />
              {saving
                ? 'Saving…'
                : `Save ${['summary', 'evidence', 'RCA', 'CAPA', '', 'effectiveness'][tab]}`}
            </button>
            {nextSection && (
              <button
                type="button"
                className="button"
                disabled={dirty || saving || processing}
                onClick={() => {
                  setTab(tabs.indexOf(nextSection));
                  sectionNavigation.current?.scrollIntoView?.({
                    behavior: 'smooth',
                    block: 'start',
                  });
                }}
              >
                Next section
                <ChevronRight size={17} />
              </button>
            )}
            {submissionReady && (
              <button
                className="button"
                disabled={saving || processing}
                onClick={() => void saveSection(true)}
              >
                {dirty ? 'Save CAPA and open submission' : 'Open submission'}
              </button>
            )}
          </div>
        </div>
      )}
      {tab === 6 && (
        <>
          {!reviewOnly && role === 'Quality Officer' && (
            <Panel title="QC Manager approval" className="no-print">
              <SubmitForApproval c={c} showSubmissionDetails />
              {c.status === 'Awaiting approval' && (
                <p role="status">
                  Complaint and RCA/CAPA report sent to the QC Manager for approval.
                </p>
              )}
            </Panel>
          )}
          {canViewReport && <CaseReport c={c} actions={outlookDraft} />}
          <Panel title="Review and activity history" className="no-print">
            {c.activity.map((a, i) => (
              <div className="activity-item" key={`${a.at}-${i}`}>
                <span className="activity-dot" />
                <div>
                  <strong>{a.text}</strong>
                  <p className="muted small">
                    {a.actor} · {dateLabel(a.at)}
                  </p>
                </div>
              </div>
            ))}
          </Panel>
        </>
      )}
    </>
  );
}
