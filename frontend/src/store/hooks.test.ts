import { act, render, renderHook, waitFor } from '@testing-library/react';
import type { Server } from 'miragejs';
import { createElement } from 'react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { makeMirageServer } from '@/__mocks__/mirageServer';
import { mockMobileSuitDetails, mockMobileSuits } from '@/__mocks__/mobileSuitMocks';
import { ROOT_ROUTE_ID } from '@/constants';
import type { Landing, Mode } from '@/types';
import { runWithConcurrency, safeFetch, sharedLog } from '@/utils';
import { requestPathsFor, stubMatchMedia, stubWebGL2 } from '@/utils/testing';

import { AppStoreProvider } from './AppStoreProvider';
import type { DetailsBySlug } from './catalogList';
import { useCatalogDetails, useHangarGate, useMode } from './hooks';
import { fetchMobileSuit } from './mobile-suits/actions';
import { initialAppState, type AppState } from './reducer';

// NOTE: with its limit fixed, nothing the detail queue is given makes
// `runWithConcurrency` reject, so the queue's failure log is reachable only through a
// module mock. It runs the real implementation unless a test overrides it once.
vi.mock('@/utils', async (importOriginal) => {
  const actualUtils = await importOriginal<typeof import('@/utils')>();
  return {
    ...actualUtils,
    runWithConcurrency: vi.fn(actualUtils.runWithConcurrency),
  };
});

const selectMobileSuitDetails = (appState: AppState) =>
  appState.mobileSuits.detailsBySlug;

/** @description Four suits Mirage knows, then two it answers with a 404. */
const mockQueuedSlugs = [
  ...mockMobileSuits.map(({ slug }) => slug),
  'unknown-suit-a',
  'unknown-suit-b',
];

const detailPathFor = (slug: string) => `/api/mobile-suits/${slug}`;

/**
 * @description Spies on `safeFetch.call`, passing each call through, and records the
 * most detail requests in flight at once.
 */
function spyOnDetailRequests() {
  const realCall = safeFetch.call;
  let runningCount = 0;
  let maxRunningCount = 0;
  const fetchSpy = vi
    .spyOn(safeFetch, 'call')
    .mockImplementation(async <T>(...args: Parameters<typeof realCall>) => {
      runningCount += 1;
      maxRunningCount = Math.max(maxRunningCount, runningCount);
      try {
        return await realCall<T>(...args);
      } finally {
        runningCount -= 1;
      }
    });
  return {
    detailPaths: () => requestPathsFor({ fetchSpy, name: fetchMobileSuit.name }),
    maxRunningCount: () => maxRunningCount,
  };
}

/** @description Renders `useCatalogDetails` for mobile suits in the real store. */
function renderCatalogDetails({
  initialState,
  slugs,
}: {
  initialState?: AppState;
  slugs: readonly string[];
}) {
  return renderHook(
    (props: { slugs: readonly string[] }) =>
      useCatalogDetails({
        fetchDetail: fetchMobileSuit,
        selectDetails: selectMobileSuitDetails,
        slugs: props.slugs,
      }),
    {
      initialProps: { slugs },
      wrapper: ({ children }) =>
        createElement(AppStoreProvider, { initialState }, children),
    },
  );
}

/**
 * @description Settles once every detail queue started so far has finished: its started
 * requests have settled and it will start no more.
 */
function finishDetailQueues(): Promise<void> {
  return act(async () => {
    await Promise.all(
      vi.mocked(runWithConcurrency).mock.results.map(({ value }) => value),
    );
  });
}

describe('store hooks', () => {
  describe('useCatalogDetails', () => {
    let server: Server;

    afterEach(() => {
      server.shutdown();
    });

    it('fetches each slug once, at most four at a time, keyed by slug', async () => {
      // --- ARRANGE
      server = makeMirageServer({ environment: 'test' });
      const { detailPaths, maxRunningCount } = spyOnDetailRequests();

      // --- ACT
      const { result } = renderCatalogDetails({ slugs: mockQueuedSlugs });

      // --- ASSERT
      expect(detailPaths()).toEqual(mockQueuedSlugs.slice(0, 4).map(detailPathFor));
      expect(result.current['unknown-suit-a']).toBeUndefined();
      expect(result.current[mockQueuedSlugs[0] ?? '']?.requestInProgress).toBe(true);

      await waitFor(() =>
        expect(result.current['unknown-suit-b']?.requestInProgress).toBe(false),
      );
      expect(detailPaths()).toEqual(mockQueuedSlugs.map(detailPathFor));
      expect(maxRunningCount()).toBe(4);
      expect(Object.keys(result.current)).toEqual(mockQueuedSlugs);
      for (const { slug } of mockMobileSuits) {
        expect(result.current[slug]?.detail).toEqual(mockMobileSuitDetails[slug]);
      }
      expect(result.current['unknown-suit-a']).toMatchObject({
        detail: null,
        isNotFound: true,
      });
    });

    it('does not refetch a slug already in the store', async () => {
      // --- ARRANGE
      server = makeMirageServer({ environment: 'test' });
      const { detailPaths } = spyOnDetailRequests();
      const [loadedSlug = '', failedSlug = '', ...missingSlugs] = mockQueuedSlugs;
      const initialState: AppState = {
        ...initialAppState,
        mobileSuits: {
          ...initialAppState.mobileSuits,
          detailsBySlug: {
            [failedSlug]: {
              detail: null,
              errorMessage: 'The mobile suit request failed.',
              isNotFound: false,
              requestInProgress: false,
            },
            [loadedSlug]: {
              detail: mockMobileSuitDetails[loadedSlug] ?? null,
              errorMessage: null,
              isNotFound: false,
              requestInProgress: false,
            },
          },
        },
      };

      // --- ACT
      const { result } = renderCatalogDetails({ initialState, slugs: mockQueuedSlugs });

      // --- ASSERT
      await waitFor(() =>
        expect(result.current['unknown-suit-b']?.requestInProgress).toBe(false),
      );
      expect(detailPaths()).toEqual(missingSlugs.map(detailPathFor));
      expect(result.current[loadedSlug]?.detail).toEqual(
        mockMobileSuitDetails[loadedSlug],
      );
      expect(result.current[failedSlug]?.errorMessage).toBe(
        'The mobile suit request failed.',
      );
    });

    it('fetches a slug listed twice once', async () => {
      server = makeMirageServer({ environment: 'test' });
      const { detailPaths } = spyOnDetailRequests();
      const [slug = ''] = mockQueuedSlugs;

      const { result } = renderCatalogDetails({ slugs: [slug, slug] });

      await waitFor(() => expect(result.current[slug]?.requestInProgress).toBe(false));
      expect(detailPaths()).toEqual([detailPathFor(slug)]);
    });

    it('fetches nothing for no slugs', () => {
      server = makeMirageServer({ environment: 'test' });
      const { detailPaths } = spyOnDetailRequests();

      const { result } = renderCatalogDetails({ slugs: [] });

      expect(detailPaths()).toEqual([]);
      expect(result.current).toEqual({});
    });

    describe('when the hook unmounts mid-queue', () => {
      it('starts no new request, and lets those in flight finish', async () => {
        server = makeMirageServer({ environment: 'test' });
        const { detailPaths } = spyOnDetailRequests();
        const { unmount } = renderCatalogDetails({ slugs: mockQueuedSlugs });

        unmount();
        await finishDetailQueues();

        expect(detailPaths()).toEqual(mockQueuedSlugs.slice(0, 4).map(detailPathFor));
      });
    });

    describe('when the hook remounts mid-queue', () => {
      it('counts the requests the old mount left running, so at most four run at once', async () => {
        // --- ARRANGE
        server = makeMirageServer({ environment: 'test' });
        const { detailPaths, maxRunningCount } = spyOnDetailRequests();
        let details: Partial<DetailsBySlug<unknown>> = {};
        // NOTE: the store outlives the hook, as the app's provider outlives the deck.
        function CatalogDetails() {
          details = useCatalogDetails({
            fetchDetail: fetchMobileSuit,
            selectDetails: selectMobileSuitDetails,
            slugs: mockQueuedSlugs,
          });
          return null;
        }
        const renderTree = (isMounted: boolean) =>
          createElement(
            AppStoreProvider,
            null,
            isMounted ? createElement(CatalogDetails) : null,
          );
        const { rerender } = render(renderTree(true));

        // --- ACT
        rerender(renderTree(false));
        rerender(renderTree(true));

        // --- ASSERT
        await waitFor(() =>
          expect(details['unknown-suit-b']?.requestInProgress).toBe(false),
        );
        expect(detailPaths()).toEqual(mockQueuedSlugs.map(detailPathFor));
        expect(maxRunningCount()).toBe(4);
      });
    });

    describe('when the slug list changes mid-queue', () => {
      it('fetches only the new slugs, never one twice', async () => {
        // --- ARRANGE
        server = makeMirageServer({ environment: 'test' });
        const { detailPaths, maxRunningCount } = spyOnDetailRequests();
        const { rerender, result } = renderCatalogDetails({ slugs: mockQueuedSlugs });
        const nextSlugs = [...mockQueuedSlugs, 'unknown-suit-c'];

        // --- ACT
        rerender({ slugs: nextSlugs });

        // --- ASSERT
        await waitFor(() =>
          expect(result.current['unknown-suit-c']?.requestInProgress).toBe(false),
        );
        await waitFor(() =>
          expect(result.current['unknown-suit-b']?.requestInProgress).toBe(false),
        );
        expect(detailPaths()).toEqual(nextSlugs.map(detailPathFor));
        expect(maxRunningCount()).toBeLessThanOrEqual(4);
      });

      it('keeps the queue running for a new array of the same slugs', async () => {
        server = makeMirageServer({ environment: 'test' });
        const { detailPaths } = spyOnDetailRequests();
        const { rerender, result } = renderCatalogDetails({ slugs: mockQueuedSlugs });

        rerender({ slugs: [...mockQueuedSlugs] });

        await waitFor(() =>
          expect(result.current['unknown-suit-b']?.requestInProgress).toBe(false),
        );
        expect(detailPaths()).toEqual(mockQueuedSlugs.map(detailPathFor));
      });
    });

    describe('when the queue fails to run', () => {
      it('logs the error', async () => {
        server = makeMirageServer({ environment: 'test' });
        const queueError = new Error('The queue broke');
        vi.mocked(runWithConcurrency).mockRejectedValueOnce(queueError);
        const errorSpy = vi
          .spyOn(sharedLog.getLogger('storeHooks'), 'error')
          .mockImplementation(() => undefined);

        renderCatalogDetails({ slugs: mockQueuedSlugs });

        await waitFor(() =>
          expect(errorSpy).toHaveBeenCalledWith(
            '[useCatalogDetails] : The detail queue failed to run',
            queueError,
          ),
        );
      });

      it('logs a rejection that is not an Error as one', async () => {
        server = makeMirageServer({ environment: 'test' });
        vi.mocked(runWithConcurrency).mockRejectedValueOnce('The queue broke');
        const errorSpy = vi
          .spyOn(sharedLog.getLogger('storeHooks'), 'error')
          .mockImplementation(() => undefined);

        renderCatalogDetails({ slugs: mockQueuedSlugs });

        await waitFor(() =>
          expect(errorSpy).toHaveBeenCalledWith(
            '[useCatalogDetails] : The detail queue failed to run',
            new Error('The queue broke'),
          ),
        );
      });
    });
  });

  describe('useMode', () => {
    /**
     * @description Renders `useMode` in a memory router whose route has `landing` as its
     * loader data (none when `undefined`), over a store whose mode is `storedMode`.
     */
    async function renderMode({
      landing,
      storedMode,
    }: {
      landing?: Landing;
      storedMode: AppState['preferences']['mode'];
    }) {
      let mode: Mode | undefined;
      function ModeProbe() {
        mode = useMode();
        return null;
      }
      const router = createMemoryRouter([
        {
          element: createElement(ModeProbe),
          path: '/',
          ...(landing === undefined
            ? {}
            : { id: ROOT_ROUTE_ID, loader: () => landing }),
        },
      ]);
      render(
        createElement(
          AppStoreProvider,
          {
            initialState: {
              ...initialAppState,
              preferences: { ...initialAppState.preferences, mode: storedMode },
            },
          },
          createElement(RouterProvider, { router }),
        ),
      );
      await waitFor(() => expect(router.state.initialized).toBe(true));
      return mode;
    }

    it("reads the store's mode once it has one", async () => {
      expect(
        await renderMode({
          landing: { mode: 'hangar', notice: null },
          storedMode: 'wiki',
        }),
      ).toBe('wiki');
    });

    it("reads the root loader's landing until the store has a mode", async () => {
      expect(
        await renderMode({
          landing: { mode: 'hangar', notice: null },
          storedMode: null,
        }),
      ).toBe('hangar');
    });

    it('is wiki with neither, as in a story with no root loader', async () => {
      expect(await renderMode({ storedMode: null })).toBe('wiki');
    });
  });

  describe('useHangarGate', () => {
    it('opens with WebGL2 and no reduced-motion preference', () => {
      stubWebGL2(true);
      stubMatchMedia(false);

      const { result } = renderHook(() => useHangarGate());

      expect(result.current).toEqual({ isOpen: true });
    });

    it('opens when the browser has no matchMedia (no preference)', () => {
      stubWebGL2(true);

      const { result } = renderHook(() => useHangarGate());

      expect(result.current).toEqual({ isOpen: true });
    });

    it('shuts for reduced motion', () => {
      stubWebGL2(true);
      stubMatchMedia(true);

      const { result } = renderHook(() => useHangarGate());

      expect(result.current).toEqual({ isOpen: false, reason: 'reduced-motion' });
    });

    it('shuts without WebGL2, which wins over reduced motion', () => {
      stubWebGL2(false);
      stubMatchMedia(true);

      const { result } = renderHook(() => useHangarGate());

      expect(result.current).toEqual({ isOpen: false, reason: 'no-webgl2' });
    });

    it('probes WebGL2 once, not on every render', () => {
      const { getContext } = stubWebGL2(true);
      stubMatchMedia(false);

      const { rerender } = renderHook(() => useHangarGate());
      rerender();
      rerender();

      expect(getContext).toHaveBeenCalledOnce();
    });

    it('follows the reduced-motion preference as it changes', () => {
      stubWebGL2(true);
      const mediaQueryList = stubMatchMedia(false);
      const { result } = renderHook(() => useHangarGate());

      act(() => mediaQueryList.setMatches(true));
      expect(result.current).toEqual({ isOpen: false, reason: 'reduced-motion' });

      act(() => mediaQueryList.setMatches(false));
      expect(result.current).toEqual({ isOpen: true });
    });

    it('stops listening on unmount', () => {
      stubWebGL2(true);
      const mediaQueryList = stubMatchMedia(false);
      const { unmount } = renderHook(() => useHangarGate());

      unmount();

      expect(mediaQueryList.removeEventListener).toHaveBeenCalledWith(
        'change',
        mediaQueryList.addEventListener.mock.calls[0]?.[1],
      );
    });
  });
});
