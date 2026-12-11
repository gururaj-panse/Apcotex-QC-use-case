import type { ReactNode } from 'react';
import { FileSearch, Inbox } from 'lucide-react';

export function PageHeader({
  eyebrow = 'COMPLAINT INTELLIGENCE',
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        <p className="muted">{description}</p>
      </div>
      <div className="heading-actions">{actions}</div>
    </div>
  );
}
export function Badge({ children, tone = '' }: { children: ReactNode; tone?: string }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}
export function StatusBadge({ status }: { status: string }) {
  return (
    <Badge
      tone={
        status === 'Closed'
          ? 'green'
          : status === 'Approved'
            ? 'teal'
            : status === 'Awaiting approval'
              ? 'amber'
              : status === 'Returned'
                ? 'red'
                : 'blue'
      }
    >
      {status}
    </Badge>
  );
}
export function Panel({
  title,
  description,
  actions,
  children,
  className = '',
}: {
  title?: string;
  description?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      {title && (
        <div className="panel-heading">
          <div>
            <h2>{title}</h2>
            {description && <p className="muted small">{description}</p>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}
export function Field({
  label,
  children,
  className = '',
}: {
  label: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={`field ${className}`}>
      <span>{label}</span>
      {children}
    </label>
  );
}
export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="empty-state">
      <Inbox size={30} />
      <h3>{title}</h3>
      <p className="muted">{description}</p>
    </div>
  );
}
export function UploadBox({
  accept,
  multiple,
  onFiles,
  title = 'Choose documents',
  description,
  disabled = false,
}: {
  accept: string;
  multiple?: boolean;
  onFiles: (files: File[]) => void;
  title?: string;
  description: string;
  disabled?: boolean;
}) {
  return (
    <label className={`upload-box ${disabled ? 'disabled' : ''}`}>
      <FileSearch size={25} />
      <strong>{title}</strong>
      <span className="small muted">{description}</span>
      <input
        type="file"
        accept={accept}
        multiple={multiple}
        disabled={disabled}
        onChange={(e) => {
          onFiles(Array.from(e.target.files ?? []));
          e.target.value = '';
        }}
      />
    </label>
  );
}
