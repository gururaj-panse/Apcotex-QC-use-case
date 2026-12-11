import type { Complaint } from '../../domain/types';
import { Field } from '../../components/ui';

export function ComplaintDetailsEditor({
  c,
  update,
}: {
  c: Complaint;
  update: (c: Complaint) => void;
}) {
  const change = (field: keyof Complaint, value: string) =>
    update({ ...c, [field]: value, summaryReviewed: false });
  return (
    <details className="editor-card">
      <summary>Edit complaint details</summary>
      <div className="form-grid two">
        {(
          [
            ['Customer', 'customer', 'text'],
            ['Product', 'product', 'text'],
            ['Batch / lot', 'batch', 'text'],
            ['Quantity (kg)', 'quantity', 'number'],
            ['Received date', 'date', 'date'],
            ['Received by', 'receivedBy', 'text'],
          ] as const
        ).map(([label, field, type]) => (
          <Field key={field} label={label}>
            <input type={type} value={c[field]} onChange={(e) => change(field, e.target.value)} />
          </Field>
        ))}
        <Field label="Complaint statement">
          <textarea value={c.statement} onChange={(e) => change('statement', e.target.value)} />
        </Field>
        <Field label="Additional information">
          <textarea value={c.other} onChange={(e) => change('other', e.target.value)} />
        </Field>
      </div>
    </details>
  );
}
