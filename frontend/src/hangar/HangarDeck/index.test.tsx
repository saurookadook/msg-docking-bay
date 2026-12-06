import { render, screen, waitFor, within } from '@testing-library/react';
import { Response as MirageResponse, type Server } from 'miragejs';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, beforeEach, describe, expect, expectTypeOf, it, vi } from 'vitest';

import {
  createDeckRoutesMock,
  createSuitHeightMock,
  mockDeckHeightlessSheetSlug,
  mockDeckNoSheetSlug,
  mockDeckOfflineSlugs,
  mockDeckSuits,
  mockDeckUnnumberedSlug,
} from '@/__mocks__/hangarDeckMocks';
import { makeMirageServer } from '@/__mocks__/mirageServer';
import { mockZakuII } from '@/__mocks__/mobileSuitMocks';
import type { MobileSuitsListResponse } from '@/api';
import { AppStoreProvider, initialAppState, type AppState } from '@/store';
import { safeFetch } from '@/utils';
import { requestPathsFor, stubResizeObserver } from '@/utils/testing';

import { HangarDeck, type HangarDeckProps } from '.';

function renderDeck({
  initialEntry = '/',
  initialState,
  onContextLost = vi.fn(),
  ...deckProps
}: Partial<HangarDeckProps> & {
  initialEntry?: string;
  initialState?: AppState;
} = {}) {
  const router = createMemoryRouter(
    [
      {
        path: '*',
        element: <HangarDeck onContextLost={onContextLost} {...deckProps} />,
      },
    ],
    { initialEntries: [initialEntry] },
  );
  return render(
    <AppStoreProvider initialState={initialState}>
      <RouterProvider router={router} />
    </AppStoreProvider>,
  );
}

async function findCageItems(): Promise<HTMLElement[]> {
  const deck = await screen.findByRole('figure');
  return within(deck).getAllByRole('listitem');
}

/** @description The store with the suits list holding `items` for `query`, loaded. */
function storedList({
  items,
  query,
}: {
  items: AppState['mobileSuits']['list']['items'];
  query: string;
}): AppState {
  return {
    ...initialAppState,
    mobileSuits: {
      ...initialAppState.mobileSuits,
      list: {
        errorMessage: null,
        items,
        meta: { limit: items.length, offset: 0, total: items.length },
        query,
        requestInProgress: false,
      },
    },
  };
}

describe('HangarDeck', () => {
  let server: Server;

  beforeEach(() => {
    stubResizeObserver();
  });

  afterEach(() => {
    server.shutdown();
  });

  it('lists the first 24 suits as cages, in a figure labelled by the scene', async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: createDeckRoutesMock(),
    });
    renderDeck({ initialEntry: '/?limit=2&q=zaku&offset=4' });

    const items = await findCageItems();

    expect(items).toHaveLength(24);
    expect(items.map((item) => within(item).getByRole('link').textContent)).toEqual(
      mockDeckSuits.slice(0, 24).map(({ name }) => name),
    );
    expect(screen.getByRole('img', { name: 'MS deck 01: 24 cages' })).toBe(
      screen.getByRole('figure').querySelector('canvas'),
    );
  });

  it("reads each cage's height, or its status, as its detail loads", async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: createDeckRoutesMock(),
    });
    renderDeck();

    const items = await findCageItems();

    await waitFor(() =>
      expect(items.some((item) => item.textContent.includes('Scanning'))).toBe(false),
    );
    const readouts = Object.fromEntries(
      mockDeckSuits.slice(0, 24).map(({ slug }, index) => [slug, items[index]]),
    );
    expect(readouts['ms-06f-zaku-ii']).toHaveTextContent('Zaku IIMS-06F17.5 m');
    expect(readouts['rx-78-2-gundam']).toHaveTextContent('18 m');
    expect(readouts['deck-suit-05']).toHaveTextContent(`${createSuitHeightMock(5)} m`);
    for (const slug of mockDeckOfflineSlugs) {
      expect(readouts[slug]).toHaveTextContent(/Offline$/);
    }
    for (const slug of [mockDeckHeightlessSheetSlug, mockDeckNoSheetSlug]) {
      expect(readouts[slug]).toHaveTextContent(/No height on file$/);
    }
    expect(readouts[mockDeckUnnumberedSlug]).toHaveTextContent(
      `Deck Suit 24${createSuitHeightMock(24)} m`,
    );
  });

  it('shows every cage scanning while the details load', async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: createDeckRoutesMock({ detailTiming: 60_000 }),
    });
    renderDeck();

    const items = await findCageItems();

    expect(items.every((item) => item.textContent.endsWith('Scanning'))).toBe(true);
  });

  it("links each cage to its suit's page", async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: createDeckRoutesMock(),
    });
    renderDeck();

    const [firstItem] = await findCageItems();

    expect(within(firstItem!).getByRole('link', { name: 'Gundam' })).toHaveAttribute(
      'href',
      '/mobile-suits/rx-78-2-gundam',
    );
  });

  it('captions the scene with the cage list alone', async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: createDeckRoutesMock(),
    });
    renderDeck();

    await findCageItems();

    const caption = screen.getByRole('figure').querySelector('figcaption');
    expect(caption?.children).toHaveLength(1);
    expect(caption?.firstElementChild).toBe(within(caption!).getByRole('list'));
    expect(caption).not.toHaveTextContent('24 cages');
  });

  it('keeps the cage list visually hidden', async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: createDeckRoutesMock(),
    });
    renderDeck();

    await findCageItems();

    expect(screen.getByRole('figure').querySelector('figcaption')).toHaveClass(
      'visually-hidden',
    );
  });

  it('puts its class and HTML attributes on the figure', async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: createDeckRoutesMock(),
    });
    renderDeck({ className: 'deck', title: 'Deck' });

    await findCageItems();

    expect(screen.getByRole('figure')).toHaveClass('deck');
    expect(screen.getByRole('figure')).toHaveAttribute('title', 'Deck');
  });

  it("keeps the figure's own id", async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: createDeckRoutesMock(),
    });
    expectTypeOf<HangarDeckProps>().not.toHaveProperty('id');
    // @ts-expect-error: the deck's props leave out 'id', but an untyped caller may pass one
    renderDeck({ id: 'deck' });

    await findCageItems();

    expect(screen.getByRole('figure')).toHaveAttribute('id', 'hangar-deck');
  });

  it('names a deck of one suit in the singular', async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: (server) => {
        server.get('/mobile-suits', (): MobileSuitsListResponse => ({
          data: [mockZakuII],
          meta: { limit: 24, offset: 0, total: 1 },
        }));
      },
    });
    renderDeck();

    expect(
      await screen.findByRole('img', { name: 'MS deck 01: 1 cage' }),
    ).toBeVisible();
  });

  it("passes 'onContextLost' to the scene", async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: createDeckRoutesMock(),
    });
    const onContextLost = vi.fn();
    renderDeck({ onContextLost });

    await findCageItems();
    screen
      .getByRole('img', { name: 'MS deck 01: 24 cages' })
      .dispatchEvent(new Event('webglcontextlost'));

    expect(onContextLost).toHaveBeenCalledOnce();
  });

  describe('when the suits list is loading', () => {
    it('shows the scanning lamp, not the deck', async () => {
      server = makeMirageServer({
        environment: 'test',
        overrides: (server) => {
          server.get('/mobile-suits', () => ({}), { timing: 60_000 });
        },
      });
      renderDeck();

      expect(await screen.findByRole('status')).toHaveTextContent('Scanning the deck');
      expect(screen.queryByRole('figure')).not.toBeInTheDocument();
    });

    it('puts its class and HTML attributes on the scanning lamp', async () => {
      server = makeMirageServer({
        environment: 'test',
        overrides: (server) => {
          server.get('/mobile-suits', () => ({}), { timing: 60_000 });
        },
      });
      renderDeck({ className: 'deck', title: 'Deck' });

      const status = await screen.findByRole('status');

      expect(status).toHaveClass('deck');
      expect(status).toHaveAttribute('title', 'Deck');
    });

    it("never shows or fetches another query's stored page", async () => {
      server = makeMirageServer({
        environment: 'test',
        overrides: createDeckRoutesMock(),
      });
      const fetchSpy = vi.spyOn(safeFetch, 'call');
      const strayCard = mockDeckSuits[25]!;
      renderDeck({ initialState: storedList({ items: [strayCard], query: 'q=deck' }) });

      expect(screen.getByRole('status')).toHaveTextContent('Scanning the deck');
      expect(await findCageItems()).toHaveLength(24);
      expect(screen.queryByText(strayCard.name)).not.toBeInTheDocument();
      expect(requestPathsFor({ fetchSpy, name: 'fetchMobileSuit' })).not.toContain(
        `/api/mobile-suits/${strayCard.slug}`,
      );
    });

    it("shows the deck's own stored page at once", () => {
      server = makeMirageServer({
        environment: 'test',
        overrides: createDeckRoutesMock(),
      });
      renderDeck({
        initialState: storedList({ items: [mockZakuII], query: 'limit=24' }),
      });

      expect(
        screen.getByRole('img', { name: 'MS deck 01: 1 cage' }),
      ).toBeInTheDocument();
    });
  });

  it("shows the API's error when the suits list fails", async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: (server) => {
        server.get(
          '/mobile-suits',
          () => new MirageResponse(503, {}, { detail: 'The deck is sealed.' }),
        );
      },
    });
    renderDeck();

    expect(await screen.findByRole('alert')).toHaveTextContent('The deck is sealed.');
    expect(screen.queryByRole('figure')).not.toBeInTheDocument();
  });

  it('puts its class and HTML attributes on the error', async () => {
    server = makeMirageServer({
      environment: 'test',
      overrides: (server) => {
        server.get(
          '/mobile-suits',
          () => new MirageResponse(503, {}, { detail: 'The deck is sealed.' }),
        );
      },
    });
    renderDeck({ className: 'deck', title: 'Deck' });

    const alert = await screen.findByRole('alert');

    expect(alert).toHaveClass('deck');
    expect(alert).toHaveAttribute('title', 'Deck');
  });
});
