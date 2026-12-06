import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { ModeToggle } from '.';

describe('ModeToggle', () => {
  it('offers the two views and checks the current one', () => {
    render(<ModeToggle mode="hangar" onModeChange={vi.fn()} />);

    expect(screen.getByRole('group', { name: 'View' })).toBeVisible();
    expect(screen.getByRole('radio', { name: 'Wiki' })).not.toBeChecked();
    expect(screen.getByRole('radio', { name: 'Hangar' })).toBeChecked();
  });

  it('reports the picked view and stays on its mode until the caller changes it', async () => {
    const user = userEvent.setup();
    const onModeChange = vi.fn();
    render(<ModeToggle mode="wiki" onModeChange={onModeChange} />);

    await user.click(screen.getByRole('radio', { name: 'Hangar' }));

    expect(onModeChange).toHaveBeenCalledExactlyOnceWith('hangar');
    expect(screen.getByRole('radio', { name: 'Wiki' })).toBeChecked();
  });
});
