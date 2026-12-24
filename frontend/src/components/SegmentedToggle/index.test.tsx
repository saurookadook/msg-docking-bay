import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { SegmentedToggle } from '.';

const mockOptions = [
  { value: 'port', label: 'Port' },
  { value: 'starboard', label: 'Starboard' },
] as const;

describe('SegmentedToggle', () => {
  it('names the group by its legend and checks the current value', () => {
    render(
      <SegmentedToggle
        legend="Side"
        onChange={vi.fn()}
        options={mockOptions}
        value="starboard"
      />,
    );

    expect(screen.getByRole('group', { name: 'Side' })).toBeVisible();
    expect(screen.getByRole('radio', { name: 'Port' })).not.toBeChecked();
    expect(screen.getByRole('radio', { name: 'Starboard' })).toBeChecked();
  });

  it('reports the picked value and stays on its value until the caller changes it', async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(
      <SegmentedToggle
        legend="Side"
        onChange={onChange}
        options={mockOptions}
        value="port"
      />,
    );

    await user.click(screen.getByRole('radio', { name: 'Starboard' }));

    expect(onChange).toHaveBeenCalledExactlyOnceWith('starboard');
    expect(screen.getByRole('radio', { name: 'Port' })).toBeChecked();
  });

  it('merges the caller class and passes fieldset attributes through', () => {
    render(
      <SegmentedToggle
        className="extra"
        title="Which side to dock on"
        legend="Side"
        onChange={vi.fn()}
        options={mockOptions}
        value="port"
      />,
    );

    const group = screen.getByRole('group', { name: 'Side' });
    expect(group).toHaveClass('segmented-toggle', 'extra');
    expect(group).toHaveAttribute('title', 'Which side to dock on');
  });
});
