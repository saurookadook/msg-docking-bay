import { vi, type MockInstance } from 'vitest';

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
