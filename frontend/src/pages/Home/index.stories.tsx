import type { Meta, StoryObj } from '@storybook/react-vite';

import { createDeckRoutesMock } from '@/__mocks__/hangarDeckMocks';
import { AppStoreProvider, initialAppState } from '@/store';

import { Home } from '.';

const meta = {
  title: 'Pages/Home',
  component: Home,
} satisfies Meta<typeof Home>;

export default meta;

type Story = StoryObj<typeof meta>;

/** @description Wiki mode: the welcome panel and the bay directory. */
export const Default: Story = {};

/**
 * @description Hangar mode: the deck, loaded on demand in place of the welcome panel.
 * The story sets the store's mode directly; in the app, `Root` sets it only while the
 * hangar gate is open.
 */
export const Hangar: Story = {
  decorators: [
    (Story) => (
      <AppStoreProvider
        initialState={{
          ...initialAppState,
          preferences: { ...initialAppState.preferences, mode: 'hangar' },
        }}
      >
        <Story />
      </AppStoreProvider>
    ),
  ],
  parameters: { layout: 'fullscreen', mirage: createDeckRoutesMock() },
};
