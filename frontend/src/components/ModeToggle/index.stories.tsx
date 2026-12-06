import type { Meta, StoryObj } from '@storybook/react-vite';
import { fn } from 'storybook/test';

import { ModeToggle } from '.';

const meta = {
  title: 'Components/ModeToggle',
  component: ModeToggle,
  args: { mode: 'wiki', onModeChange: fn() },
} satisfies Meta<typeof ModeToggle>;

export default meta;

type Story = StoryObj<typeof meta>;

/**
 * @description Pick a view to switch the deck between its wiki pages and the hangar.
 * Controlled: the story keeps `mode` fixed and logs the pick.
 */
export const Default: Story = {};

export const Hangar: Story = {
  args: { mode: 'hangar' },
};
