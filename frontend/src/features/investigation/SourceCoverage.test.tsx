import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { SourceCoverage } from './SourceCoverage';

it('shows complete workbook coverage and distinguishes compaction from omission', () => {
  render(
    <SourceCoverage
      entries={[
        {
          id: 'workbook',
          name: 'Complaint.xlsx',
          included_sections: 160,
          total_sections: 160,
          omitted_sections: 0,
          excerpt_count: 113,
          compacted_sections: 47,
        },
      ]}
    />,
  );
  expect(screen.getByText('Source coverage · all parsed sections included')).toBeInTheDocument();
  expect(screen.getByText(/160 \/ 160 sections covered in 113 text excerpts/)).toHaveTextContent(
    '47 repeated sections combined',
  );
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
  expect(screen.queryByText(/omitted/)).not.toBeInTheDocument();
});

it('keeps genuine omissions visible as a completed-draft advisory', () => {
  render(
    <SourceCoverage
      entries={[
        {
          id: 'large',
          name: 'Large.pdf',
          included_sections: 3,
          total_sections: 5,
          omitted_sections: 2,
        },
        {
          id: 'notes',
          name: 'Evidence.txt',
          included_sections: 19,
          total_sections: 19,
          omitted_sections: 0,
        },
      ]}
    />,
  );
  expect(screen.getByText('Draft generated with partial source context')).toBeInTheDocument();
  expect(screen.getByRole('status')).toHaveTextContent('Generation completed.');
  expect(screen.getByText(/Large.pdf:/)).toHaveTextContent('2 omitted');
  expect(screen.getByText(/Evidence.txt:/)).toHaveTextContent('19 / 19 sections covered');
});

it('does not show source coverage before a generation returns it', () => {
  const { container } = render(<SourceCoverage entries={[]} />);
  expect(container).toBeEmptyDOMElement();
});
