import type { Meta, StoryObj } from '@storybook/react-vite';
import { fn } from 'storybook/test';

import { mockHangarCages, mockSmallHangarCages } from '@/__mocks__/hangarMocks';

import { HangarScene } from '.';

const meta = {
  title: 'Hangar/HangarScene',
  component: HangarScene,
  args: {
    cages: mockHangarCages,
    label: 'MS deck 01',
    onContextLost: fn(),
    // NOTE: the scene fills its container; the hangar deck sizes it in the app.
    style: { blockSize: 'min(80vh, 48rem)' },
  },
} satisfies Meta<typeof HangarScene>;

export default meta;

type Story = StoryObj<typeof meta>;

/**
 * @description A full deck of 24 cages: placeholder suits from 12 m to 40 m, and amber
 * (`pending`), red (`offline`) and grey (`no-data`) lamps on the empty cages. Drag to
 * orbit, scroll to zoom; switch the shift to see the palette follow it.
 */
export const FullDeck: Story = {};

/** @description Five cages, one row: two suits and one lamp in each other state. */
export const SmallDeck: Story = {
  args: { cages: mockSmallHangarCages },
};
