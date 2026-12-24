import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { Server } from 'miragejs';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { makeMirageServer } from '@/__mocks__/mirageServer';
import {
  HANGAR_GATE_MESSAGES,
  HANGAR_NOTICE_SS_KEY,
  MODE_LS_KEY,
  SHIFT_LS_KEY,
} from '@/constants';
import {
  BROWSER_GATE_REASONS,
  renderWithProviders,
  spyOnPageReload,
  stubMatchMedia,
  stubOpenHangarGate,
  stubShutHangarGate,
} from '@/utils/testing';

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
      stubOpenHangarGate();
    });

    it('stores hangar and reloads into it when the gate is open', async () => {
      const user = userEvent.setup();
      const reload = spyOnPageReload();
      renderWithProviders({ initialEntries: ['/'] });

      await user.click(await screen.findByRole('radio', { name: 'Hangar' }));

      expect(localStorage.getItem(MODE_LS_KEY)).toBe('"hangar"');
      expect(reload).toHaveBeenCalledOnce();
    });

    it('stores wiki and reloads into it from hangar mode', async () => {
      const user = userEvent.setup();
      const reload = spyOnPageReload();
      localStorage.setItem(MODE_LS_KEY, JSON.stringify('hangar'));
      renderWithProviders({ initialEntries: ['/'] });

      expect(await screen.findByRole('radio', { name: 'Hangar' })).toBeChecked();
      await user.click(screen.getByRole('radio', { name: 'Wiki' }));

      expect(localStorage.getItem(MODE_LS_KEY)).toBe('"wiki"');
      expect(reload).toHaveBeenCalledOnce();
    });

    it.each(BROWSER_GATE_REASONS)(
      "refuses hangar when the gate shuts for '%s': stores nothing, stays put and says why",
      async (reason) => {
        const user = userEvent.setup();
        const reload = spyOnPageReload();
        stubShutHangarGate(reason);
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
      stubShutHangarGate('reduced-motion');
      renderWithProviders({ initialEntries: ['/'] });

      await user.click(await screen.findByRole('radio', { name: 'Hangar' }));
      await user.click(await screen.findByRole('button', { name: 'Dismiss' }));

      expect(screen.queryByText(HANGAR_GATE_MESSAGES['reduced-motion'])).toBeNull();
    });
  });

  describe('when a drop to wiki mode has reloaded the page', () => {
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

  describe('when the visitor navigates within the app', () => {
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
      stubOpenHangarGate();
    });

    it('shows over a page with no hangar view in hangar mode', async () => {
      localStorage.setItem(MODE_LS_KEY, JSON.stringify('hangar'));
      renderWithProviders({ initialEntries: ['/mobile-suits'] });

      const main = await screen.findByRole('main');
      expect(await within(main).findByText(BAY_NOTICE)).toBeVisible();
      // NOTE: the page's own status regions follow the notice, which comes first.
      expect(within(main).getAllByRole('status')[0]).toHaveTextContent(BAY_NOTICE);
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
      const reload = spyOnPageReload();
      const reducedMotion = stubMatchMedia(false);
      localStorage.setItem(MODE_LS_KEY, JSON.stringify('hangar'));
      renderWithProviders({ initialEntries: ['/mobile-suits'] });
      expect(await screen.findByText(BAY_NOTICE)).toBeVisible();

      reducedMotion.setMatches(true);

      await waitFor(() => expect(reload).toHaveBeenCalledOnce());
      expect(localStorage.getItem(MODE_LS_KEY)).toBe('"wiki"');
      expect(sessionStorage.getItem(HANGAR_NOTICE_SS_KEY)).toBe('"reduced-motion"');
      // NOTE: the drop reloads in the same effect that dispatches wiki mode, so the
      // reload can be seen before React commits the render that removes the notice.
      await waitFor(() => expect(screen.queryByText(BAY_NOTICE)).toBeNull());
    });
  });
});
