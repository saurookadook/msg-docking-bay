import { vi, type MockInstance } from 'vitest';

import type { HangarGateReason } from '@/types';
import { pageReload } from '@/utils';

/** @description A stubbed `MediaQueryList` whose `matches` a test can flip. */
export type MediaQueryListStub = {
  addEventListener: ReturnType<typeof vi.fn>;
  removeEventListener: ReturnType<typeof vi.fn>;
  /** @description Sets `matches` and calls every `change` listener, as the browser does. */
  setMatches: (matches: boolean) => void;
};

/**
 * @description Stubs `window.matchMedia`, which jsdom lacks, with one media query list
 * that every query shares. `setupTests` unstubs it after each test.
 */
export function stubMatchMedia(matches: boolean): MediaQueryListStub {
  const listeners = new Set<() => void>();
  const mediaQueryList = {
    matches,
    addEventListener: vi.fn((_type: string, listener: () => void) => {
      listeners.add(listener);
    }),
    removeEventListener: vi.fn((_type: string, listener: () => void) => {
      listeners.delete(listener);
    }),
  };
  vi.stubGlobal(
    'matchMedia',
    vi.fn(() => mediaQueryList),
  );
  return {
    addEventListener: mediaQueryList.addEventListener,
    removeEventListener: mediaQueryList.removeEventListener,
    setMatches: (nextMatches) => {
      mediaQueryList.matches = nextMatches;
      for (const listener of listeners) listener();
    },
  };
}

/**
 * @description Stubs `HTMLCanvasElement.prototype.getContext`, which jsdom does not
 * implement, to return a WebGL2 context or `null`. `setupTests` restores it after each
 * test.
 * @returns the `getContext` spy, and the probe context's `loseContext` spy
 */
export function stubWebGL2(isSupported: boolean): {
  getContext: MockInstance;
  loseContext: ReturnType<typeof vi.fn>;
} {
  const loseContext = vi.fn();
  const context = { getExtension: () => ({ loseContext }) };
  const getContext = vi
    .spyOn(HTMLCanvasElement.prototype, 'getContext')
    .mockReturnValue(
      isSupported ? (context as unknown as WebGL2RenderingContext) : null,
    );
  return { getContext, loseContext };
}

/**
 * @description Stubs `ResizeObserver`, which jsdom lacks and R3F's `<Canvas>` needs to
 * mount. It never reports a size, so the canvas stays 0 × 0 and R3F never creates a
 * WebGL renderer. `setupTests` unstubs it after each test.
 */
export function stubResizeObserver(): void {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      disconnect() {}
      observe() {}
      unobserve() {}
    },
  );
}

/** @description Spies on the page reload, which jsdom cannot do, and stops it. */
export function spyOnPageReload(): MockInstance {
  return vi.spyOn(pageReload, 'reload').mockImplementation(() => {});
}

/**
 * @description Stubs what an open hangar gate needs: WebGL2, and `ResizeObserver` so the
 * scene's `<Canvas>` mounts. Reduced motion stays off, since jsdom has no `matchMedia`.
 */
export function stubOpenHangarGate(): void {
  stubResizeObserver();
  stubWebGL2(true);
}

/** @description A reason the browser's own checks give for shutting the hangar gate. */
export type BrowserGateReason = Exclude<HangarGateReason, 'context-lost'>;

/** @description The stub that shuts the hangar gate, keyed by the reason it gives. */
const HANGAR_GATE_SHUTTERS: Readonly<Record<BrowserGateReason, () => void>> = {
  'no-webgl2': () => {
    stubWebGL2(false);
  },
  'reduced-motion': () => {
    stubMatchMedia(true);
  },
};

/** @description Every reason the browser's own checks can shut the hangar gate for. */
export const BROWSER_GATE_REASONS = Object.keys(
  HANGAR_GATE_SHUTTERS,
) as readonly BrowserGateReason[];

/** @description Shuts the hangar gate for `reason`, over any open-gate stubs. */
export function stubShutHangarGate(reason: BrowserGateReason): void {
  HANGAR_GATE_SHUTTERS[reason]();
}
