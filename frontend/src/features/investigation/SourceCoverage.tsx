import type { ContextCoverage } from '../../services/workspaceApi';

export function SourceCoverage({ entries }: { entries: ContextCoverage[] }) {
  if (!entries.length) return null;
  const partial = entries.some((entry) => entry.omitted_sections > 0);
  return (
    <details className={partial ? 'callout warning' : 'editor-card'} open={partial}>
      <summary>
        {partial
          ? 'Draft generated with partial source context'
          : 'Source coverage · all parsed sections included'}
      </summary>
      {partial ? (
        <p role="status">
          Generation completed. Some source sections exceeded the context budget. Review the
          originals and add focused evidence if omitted sections may affect the conclusion.
        </p>
      ) : (
        <p>All parsed source sections were included within the context budget.</p>
      )}
      <p className="small muted">
        Identical section text is sent once with all source locations preserved. This reduces
        repetition without dropping evidence. Coverage does not verify the source findings.
      </p>
      <ul>
        {entries.map((entry) => (
          <li key={entry.id}>
            {entry.name}: {entry.included_sections} / {entry.total_sections} sections covered
            {entry.excerpt_count !== undefined && ` in ${entry.excerpt_count} text excerpts`}
            {Boolean(entry.compacted_sections) &&
              `; ${entry.compacted_sections} repeated sections combined`}
            {entry.omitted_sections > 0 && `; ${entry.omitted_sections} omitted`}.
          </li>
        ))}
      </ul>
    </details>
  );
}
