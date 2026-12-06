import type { Meta, StoryObj } from '@storybook/react-vite';
import { Response as MirageResponse, type Server } from 'miragejs';
import { fn } from 'storybook/test';

import { createDeckRoutesMock } from '@/__mocks__/hangarDeckMocks';

import { HangarDeck } from '.';

const meta = {
  title: 'Hangar/HangarDeck',
  component: HangarDeck,
  args: { onContextLost: fn() },
  parameters: { layout: 'fullscreen', mirage: createDeckRoutesMock() },
} satisfies Meta<typeof HangarDeck>;

export default meta;

type Story = StoryObj<typeof meta>;

/**
 * @description The first 24 of 26 fixture suits. Cages fill four at a time: most with a
 * suit at its height, two `offline` (their details fail) and two `no-data` (no height
 * on file). Tab into the deck to show its cage list.
 */
export const Default: Story = {};

/** @description The suits list has loaded; every detail is still on its way. */
export const DetailsLoading: Story = {
  parameters: { mirage: createDeckRoutesMock({ detailTiming: 60 * 60_000 }) },
};

export const ListLoading: Story = {
  parameters: {
    mirage: (server: Server) => {
      server.get('/mobile-suits', () => ({}), { timing: 60 * 60_000 });
    },
  },
};

export const ListFailed: Story = {
  parameters: {
    mirage: (server: Server) => {
      server.get(
        '/mobile-suits',
        () => new MirageResponse(503, {}, { detail: 'The deck is sealed.' }),
      );
    },
  },
};
