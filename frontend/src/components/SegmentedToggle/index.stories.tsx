import type { Meta, StoryObj } from '@storybook/react-vite';
import { fn } from 'storybook/test';

import { SegmentedToggle } from '.';

const meta = {
  title: 'Components/SegmentedToggle',
  component: SegmentedToggle,
  args: {
    legend: 'Side',
    onChange: fn(),
    options: [
      { value: 'port', label: 'Port' },
      { value: 'starboard', label: 'Starboard' },
    ],
    value: 'port',
  },
} satisfies Meta<typeof SegmentedToggle>;

export default meta;

type Story = StoryObj<typeof meta>;

/**
 * @description A breaker row of radio segments. Controlled: the story keeps `value`
 * fixed and logs the pick.
 */
export const Default: Story = {};

/** @description More segments, with the last one checked. */
export const ThreeSegments: Story = {
  args: {
    legend: 'Deck',
    options: [
      { value: 'upper', label: 'Upper' },
      { value: 'middle', label: 'Middle' },
      { value: 'lower', label: 'Lower' },
    ],
    value: 'lower',
  },
};
