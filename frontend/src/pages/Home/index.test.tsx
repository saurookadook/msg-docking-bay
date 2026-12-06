import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { Server } from 'miragejs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { makeMirageServer } from '@/__mocks__/mirageServer';
import { HANGAR_GATE_MESSAGES, HANGAR_NOTICE_SS_KEY, MODE_LS_KEY } from '@/constants';
import { pageReload } from '@/utils';
import {
  renderWithProviders,
  stubMatchMedia,
  stubResizeObserver,
  stubWebGL2,
} from '@/utils/testing';

/** @description Spies on the page reload, which jsdom cannot do. */
const spyOnReload = () => vi.spyOn(pageReload, 'reload').mockImplementation(() => {});

const storeMode = (mode: string) =>
  localStorage.setItem(MODE_LS_KEY, JSON.stringify(mode));

const storedMode = () => localStorage.getItem(MODE_LS_KEY);

/** @description The hangar deck's figure, once the lazy chunk and the suits list load. */
const findHangarDeck = () => screen.findByRole('figure', {}, { timeout: 5000 });

const findWelcome = () => screen.findByRole('region', { name: 'Welcome aboard' });

/**
 * @description Records whether the welcome panel (`#home`) is ever added to the page,
 * even if it is removed again before anything could look.
 */
function watchForWelcome() {
  let isWelcomeAdded = false;
  const observer = new MutationObserver((mutations) => {
    for (const { addedNodes } of mutations) {
      for (const node of addedNodes) {
        if (
          node instanceof Element &&
          (node.id === 'home' || node.querySelector('#home') != null)
        ) {
          isWelcomeAdded = true;
        }
      }
    }
  });
  observer.observe(document.body, { childList: true, subtree: true });
  return {
    wasWelcomeAdded: () => {
      observer.disconnect();
      return isWelcomeAdded;
    },
  };
}

describe('Home', () => {
  let server: Server;

  beforeEach(() => {
    server = makeMirageServer({ environment: 'test' });
  });

  afterEach(() => {
    server.shutdown();
  });

  it('renders the welcome section at the root path', async () => {
    renderWithProviders({ initialEntries: ['/'] });

    const homeSection = await screen.findByRole('region', { name: 'Welcome aboard' });
    expect(
      within(homeSection).getByRole('heading', { level: 2, name: 'Welcome aboard' }),
    ).toBeVisible();
  });

  it('lists every bay, each opening its roster', async () => {
    const user = userEvent.setup();
    renderWithProviders({ initialEntries: ['/'] });

    const directory = await screen.findByRole('navigation', { name: 'Bay directory' });
    expect(
      within(directory)
        .getAllByRole('link')
        .map(({ textContent }) => textContent),
    ).toEqual(['Mobile Suits', 'Personnel', 'Organizations', 'Works', 'Designers']);
    await user.click(within(directory).getByRole('link', { name: 'Works' }));

    expect(
      await screen.findByRole('heading', { level: 2, name: /Works/ }),
    ).toBeVisible();
  });

  it('navigates to the health check page from its link', async () => {
    const user = userEvent.setup();
    renderWithProviders({ initialEntries: ['/'] });

    const homeSection = await screen.findByRole('region', { name: 'Welcome aboard' });
    await user.click(
      within(homeSection).getByRole('link', { name: 'health check page' }),
    );

    expect(
      await screen.findByRole('heading', { level: 2, name: 'Health Check' }),
    ).toBeVisible();
  });

  describe('in hangar mode', () => {
    beforeEach(() => {
      stubResizeObserver();
      stubWebGL2(true);
    });

    it('shows the hangar deck in place of the welcome panel', async () => {
      const reload = spyOnReload();
      storeMode('hangar');
      renderWithProviders({ initialEntries: ['/'] });

      expect(await findHangarDeck()).toBeVisible();
      expect(screen.getByRole('region', { name: 'Hangar deck' })).toContainElement(
        screen.getByRole('figure'),
      );
      expect(screen.queryByRole('region', { name: 'Welcome aboard' })).toBeNull();
      expect(reload).not.toHaveBeenCalled();
    });

    it('never renders the welcome panel on the way in', async () => {
      storeMode('hangar');
      const { wasWelcomeAdded } = watchForWelcome();

      renderWithProviders({ initialEntries: ['/'] });
      await findHangarDeck();

      expect(wasWelcomeAdded()).toBe(false);
    });

    it.each([
      ['reduced motion is on', 'reduced-motion', () => stubMatchMedia(true)],
      ['the browser has no WebGL2', 'no-webgl2', () => stubWebGL2(false)],
    ] as const)(
      'refuses a stored hangar when %s: stores wiki and says why',
      async (_when, reason, shutGate) => {
        const reload = spyOnReload();
        shutGate();
        storeMode('hangar');
        renderWithProviders({ initialEntries: ['/'] });

        expect(await findWelcome()).toBeVisible();
        expect(await screen.findByText(HANGAR_GATE_MESSAGES[reason])).toBeVisible();
        expect(screen.queryByRole('figure')).toBeNull();
        expect(storedMode()).toBe('"wiki"');
        expect(reload).not.toHaveBeenCalled();
      },
    );

    it('drops to wiki and reloads when reduced motion turns on mid-visit', async () => {
      const reload = spyOnReload();
      const reducedMotion = stubMatchMedia(false);
      storeMode('hangar');
      renderWithProviders({ initialEntries: ['/'] });
      await findHangarDeck();

      reducedMotion.setMatches(true);

      await waitFor(() => expect(reload).toHaveBeenCalledOnce());
      expect(storedMode()).toBe('"wiki"');
      expect(sessionStorage.getItem(HANGAR_NOTICE_SS_KEY)).toBe('"reduced-motion"');
    });

    it('drops to wiki and reloads when the scene loses its WebGL context', async () => {
      const reload = spyOnReload();
      storeMode('hangar');
      renderWithProviders({ initialEntries: ['/'] });

      (await findHangarDeck())
        .querySelector('canvas')
        ?.dispatchEvent(new Event('webglcontextlost'));

      expect(reload).toHaveBeenCalledOnce();
      expect(storedMode()).toBe('"wiki"');
      expect(sessionStorage.getItem(HANGAR_NOTICE_SS_KEY)).toBe('"context-lost"');
    });
  });

  describe("with '?view'", () => {
    beforeEach(() => {
      stubResizeObserver();
      stubWebGL2(true);
    });

    it("stores '?view=hangar', removes the param and shows the deck without reloading", async () => {
      const reload = spyOnReload();
      const { router } = renderWithProviders({
        initialEntries: ['/?view=hangar&q=zaku'],
      });

      expect(await findHangarDeck()).toBeVisible();
      expect(storedMode()).toBe('"hangar"');
      expect(router.state.location.search).toBe('?q=zaku');
      expect(reload).not.toHaveBeenCalled();
    });

    it("stores '?view=wiki' over a stored hangar and removes the param", async () => {
      const reload = spyOnReload();
      storeMode('hangar');
      const { router } = renderWithProviders({ initialEntries: ['/?view=wiki'] });

      expect(await findWelcome()).toBeVisible();
      expect(storedMode()).toBe('"wiki"');
      expect(router.state.location.search).toBe('');
      expect(reload).not.toHaveBeenCalled();
    });

    it("refuses '?view=hangar' with the gate shut: stores wiki and says why", async () => {
      const reload = spyOnReload();
      stubMatchMedia(true);
      const { router } = renderWithProviders({ initialEntries: ['/?view=hangar'] });

      expect(await findWelcome()).toBeVisible();
      expect(
        await screen.findByText(HANGAR_GATE_MESSAGES['reduced-motion']),
      ).toBeVisible();
      expect(storedMode()).toBe('"wiki"');
      expect(router.state.location.search).toBe('');
      expect(reload).not.toHaveBeenCalled();
    });

    it('leaves a view it does not know in the URL, and the stored mode alone', async () => {
      const { router } = renderWithProviders({ initialEntries: ['/?view=cockpit'] });

      expect(await findWelcome()).toBeVisible();
      expect(storedMode()).toBeNull();
      expect(router.state.location.search).toBe('?view=cockpit');
    });
  });
});
