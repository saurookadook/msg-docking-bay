import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { Server } from 'miragejs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { makeMirageServer } from '@/__mocks__/mirageServer';
import {
  HANGAR_GATE_MESSAGES,
  HANGAR_NOTICE_SS_KEY,
  MODE_LS_KEY,
  SHIFT_LS_KEY,
} from '@/constants';
import { pageReload } from '@/utils';
import {
  renderWithProviders,
  stubMatchMedia,
  stubResizeObserver,
  stubWebGL2,
} from '@/utils/testing';

/** @description Spies on the page reload, which jsdom cannot do. */
const spyOnReload = () => vi.spyOn(pageReload, 'reload').mockImplementation(() => {});

const BAY_NOTICE = 'Hangar view for this bay is offline — showing wiki view';

describe('Root', () => {
  let server: Server;

  beforeEach(() => {
    server = makeMirageServer({ environment: 'test' });
  });

  afterEach(() => {
    server.shutdown();
  });

  it('shows the deck status bar with the bay name and the shift toggle', async () => {
    renderWithProviders({ initialEntries: ['/'] });

    const statusBar = await screen.findByRole('banner');
    expect(
      within(statusBar).getByRole('heading', { level: 1, name: 'MSG Docking Bay' }),
    ).toBeVisible();
    expect(within(statusBar).getByText('Deck online')).toBeVisible();
    expect(within(statusBar).getByRole('group', { name: 'View' })).toBeVisible();
    expect(within(statusBar).getByRole('group', { name: 'Shift' })).toBeVisible();
  });

  it.each(['Mobile Suits', 'Personnel', 'Organizations', 'Works', 'Designers'])(
    'opens the %s roster from its bay sign',
    async (label) => {
      const user = userEvent.setup();
      renderWithProviders({ initialEntries: ['/'] });

      const bays = await screen.findByRole('navigation', { name: 'Bays' });
      await user.click(within(bays).getByRole('link', { name: label }));

      expect(
        await screen.findByRole('heading', { level: 2, name: new RegExp(label) }),
      ).toBeVisible();
    },
  );

  it('starts the shift toggle on the stored shift', async () => {
    localStorage.setItem(SHIFT_LS_KEY, JSON.stringify('night'));
    renderWithProviders({ initialEntries: ['/'] });

    // NOTE: the toggle shows `auto` until `hydrateShift` runs after mount.
    const nightRadio = await screen.findByRole('radio', { name: 'Night' });
    await waitFor(() => expect(nightRadio).toBeChecked());
    expect(document.documentElement).toHaveAttribute('data-shift', 'night');
  });

  it('credits the sources and disclaims the franchise in the footer', async () => {
    renderWithProviders({ initialEntries: ['/'] });

    const footer = await screen.findByRole('contentinfo');
    expect(within(footer).getByText(/unofficial fan project/)).toBeVisible();
    expect(within(footer).getByRole('link', { name: 'Gundam Wiki' })).toHaveAttribute(
      'href',
      'https://gundam.fandom.com/',
    );
  });

  it('reaches the health check from the footer and home from the bay name', async () => {
    const user = userEvent.setup();
    renderWithProviders({ initialEntries: ['/'] });

    await user.click(
      within(await screen.findByRole('contentinfo')).getByRole('link', {
        name: 'Deck systems',
      }),
    );
    expect(
      await screen.findByRole('heading', { level: 2, name: 'Health Check' }),
    ).toBeVisible();

    await user.click(screen.getByRole('link', { name: 'MSG Docking Bay' }));
    expect(
      await screen.findByRole('heading', { level: 2, name: 'Welcome aboard' }),
    ).toBeVisible();
  });

  describe('view toggle', () => {
    beforeEach(() => {
      stubResizeObserver();
    });

    it('stores hangar and reloads into it when the gate is open', async () => {
      const user = userEvent.setup();
      const reload = spyOnReload();
      stubWebGL2(true);
      renderWithProviders({ initialEntries: ['/'] });

      await user.click(await screen.findByRole('radio', { name: 'Hangar' }));

      expect(localStorage.getItem(MODE_LS_KEY)).toBe('"hangar"');
      expect(reload).toHaveBeenCalledOnce();
    });

    it('stores wiki and reloads into it from hangar mode', async () => {
      const user = userEvent.setup();
      const reload = spyOnReload();
      stubWebGL2(true);
      localStorage.setItem(MODE_LS_KEY, JSON.stringify('hangar'));
      renderWithProviders({ initialEntries: ['/'] });

      expect(await screen.findByRole('radio', { name: 'Hangar' })).toBeChecked();
      await user.click(screen.getByRole('radio', { name: 'Wiki' }));

      expect(localStorage.getItem(MODE_LS_KEY)).toBe('"wiki"');
      expect(reload).toHaveBeenCalledOnce();
    });

    it.each([
      ['reduced motion is on', 'reduced-motion', () => stubMatchMedia(true)],
      ['the browser has no WebGL2', 'no-webgl2', () => stubWebGL2(false)],
    ] as const)(
      'refuses hangar when %s: stores nothing, stays put and says why',
      async (_when, reason, shutGate) => {
        const user = userEvent.setup();
        const reload = spyOnReload();
        stubWebGL2(true);
        shutGate();
        renderWithProviders({ initialEntries: ['/'] });

        await user.click(await screen.findByRole('radio', { name: 'Hangar' }));

        expect(await screen.findByText(HANGAR_GATE_MESSAGES[reason])).toBeVisible();
        expect(screen.getByRole('radio', { name: 'Wiki' })).toBeChecked();
        expect(localStorage.getItem(MODE_LS_KEY)).toBeNull();
        expect(reload).not.toHaveBeenCalled();
      },
    );

    it('closes the refusal from its dismiss button', async () => {
      const user = userEvent.setup();
      stubMatchMedia(true);
      renderWithProviders({ initialEntries: ['/'] });

      await user.click(await screen.findByRole('radio', { name: 'Hangar' }));
      await user.click(await screen.findByRole('button', { name: 'Dismiss' }));

      expect(screen.queryByText(HANGAR_GATE_MESSAGES['reduced-motion'])).toBeNull();
    });
  });

  describe('after a drop to wiki mode reloads the page', () => {
    it('shows why the hangar shut, and clears the reason so it shows once', async () => {
      sessionStorage.setItem(HANGAR_NOTICE_SS_KEY, JSON.stringify('context-lost'));
      renderWithProviders({ initialEntries: ['/'] });

      expect(
        await screen.findByText(HANGAR_GATE_MESSAGES['context-lost']),
      ).toBeVisible();
      expect(sessionStorage.getItem(HANGAR_NOTICE_SS_KEY)).toBeNull();
      expect(screen.getByRole('radio', { name: 'Wiki' })).toBeChecked();
    });
  });

  describe('on an in-app navigation', () => {
    it('does not resolve the landing again, so a notice never shows twice', async () => {
      const { router } = renderWithProviders({ initialEntries: ['/'] });
      await screen.findByRole('banner');
      sessionStorage.setItem(HANGAR_NOTICE_SS_KEY, JSON.stringify('context-lost'));

      await act(() => router.navigate('/mobile-suits?offset=50'));

      expect(
        await screen.findByRole('heading', { level: 2, name: /Mobile Suits/ }),
      ).toBeVisible();
      expect(screen.queryByText(HANGAR_GATE_MESSAGES['context-lost'])).toBeNull();
      expect(sessionStorage.getItem(HANGAR_NOTICE_SS_KEY)).toBe('"context-lost"');
    });
  });

  describe('bay notice', () => {
    beforeEach(() => {
      stubResizeObserver();
      stubWebGL2(true);
    });

    it('shows over a page with no hangar view in hangar mode', async () => {
      localStorage.setItem(MODE_LS_KEY, JSON.stringify('hangar'));
      renderWithProviders({ initialEntries: ['/mobile-suits'] });

      const notice = await within(await screen.findByRole('main')).findByText(
        BAY_NOTICE,
      );
      expect(notice).toBeVisible();
      expect(notice.closest('[role="status"]')).not.toBeNull();
      expect(
        await screen.findByRole('heading', { level: 2, name: /Mobile Suits/ }),
      ).toBeVisible();
    });

    it('does not show on the home page, which has a hangar view', async () => {
      localStorage.setItem(MODE_LS_KEY, JSON.stringify('hangar'));
      renderWithProviders({ initialEntries: ['/'] });

      await screen.findByRole('figure', {}, { timeout: 5000 });

      expect(screen.queryByText(BAY_NOTICE)).toBeNull();
    });

    it('does not show in wiki mode', async () => {
      renderWithProviders({ initialEntries: ['/mobile-suits'] });

      expect(
        await screen.findByRole('heading', { level: 2, name: /Mobile Suits/ }),
      ).toBeVisible();
      expect(screen.queryByText(BAY_NOTICE)).toBeNull();
    });

    it('drops to wiki and reloads when the gate shuts mid-visit', async () => {
      const reload = spyOnReload();
      const reducedMotion = stubMatchMedia(false);
      localStorage.setItem(MODE_LS_KEY, JSON.stringify('hangar'));
      renderWithProviders({ initialEntries: ['/mobile-suits'] });
      expect(await screen.findByText(BAY_NOTICE)).toBeVisible();

      reducedMotion.setMatches(true);

      await waitFor(() => expect(reload).toHaveBeenCalledOnce());
      expect(localStorage.getItem(MODE_LS_KEY)).toBe('"wiki"');
      expect(sessionStorage.getItem(HANGAR_NOTICE_SS_KEY)).toBe('"reduced-motion"');
      expect(screen.queryByText(BAY_NOTICE)).toBeNull();
    });
  });
});
