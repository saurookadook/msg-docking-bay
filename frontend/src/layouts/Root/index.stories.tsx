import type { Meta, StoryObj } from '@storybook/react-vite';

import { resolveLanding } from '@/app/landing';
import { HANGAR_NOTICE_SS_KEY, MODE_LS_KEY } from '@/constants';

import { Root } from '.';

const meta = {
  title: 'Layouts/Root',
  component: Root,
  // NOTE: `Root` reads the landing its route's loader resolves, as in the app.
  parameters: { layout: 'fullscreen', loader: resolveLanding },
} satisfies Meta<typeof Root>;

export default meta;

type Story = StoryObj<typeof meta>;

/** @description The shell with an empty deck; the page goes where the outlet is. */
export const Default: Story = {};

/**
 * @description Hangar mode on a bay with no hangar view: the notice sits over the page.
 * The story stores hangar for its run, then puts the stored mode back. With reduced
 * motion on, or no WebGL2, the hangar is refused instead and the Toast says why.
 */
export const HangarViewOffline: Story = {
  parameters: { route: '/mobile-suits' },
  beforeEach() {
    const storedMode = localStorage.getItem(MODE_LS_KEY);
    localStorage.setItem(MODE_LS_KEY, JSON.stringify('hangar'));
    return () => {
      if (storedMode == null) localStorage.removeItem(MODE_LS_KEY);
      else localStorage.setItem(MODE_LS_KEY, storedMode);
    };
  },
};

/**
 * @description The page that reloads after the hangar lost its WebGL context: the Toast
 * says why the deck is in wiki mode.
 */
export const AfterContextLost: Story = {
  beforeEach() {
    sessionStorage.setItem(HANGAR_NOTICE_SS_KEY, JSON.stringify('context-lost'));
  },
};
