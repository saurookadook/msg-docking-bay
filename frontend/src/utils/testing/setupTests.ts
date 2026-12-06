import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach, beforeEach, vi } from 'vitest';

import { sharedLog } from '@/utils';

import { stubWebGL2 } from './browserStubs';

// NOTE: the test run is a process entry point, so it sets the log level once (LOG-2).
// Expected request failures log at `error`; set LOG_LEVEL=DEBUG to see them.
sharedLog.setLevel(process.env.LOG_LEVEL === undefined ? 'SILENT' : 'DEBUG', false);

// NOTE: jsdom has no WebGL, and logs "Not implemented" each time the hangar gate
// probes for it. Every test starts without WebGL2; one that needs it calls
// `stubWebGL2(true)`. The stub also goes on here, before any test file is imported:
// `App` builds its browser router on import, and that runs the root loader's probe.
stubWebGL2(false);

beforeEach(() => {
  stubWebGL2(false);
});

afterEach(async () => {
  cleanup();
  vi.clearAllMocks();
  vi.restoreAllMocks();
  // NOTE: jsdom lacks matchMedia, so tests stub it as a global (browserStubs).
  vi.unstubAllGlobals();
  // NOTE: the shift persists in storage and on <html>, which outlive each test (TEST-8).
  localStorage.clear();
  // NOTE: the hangar notice survives a reload in sessionStorage (hangarNotice).
  sessionStorage.clear();
  delete document.documentElement.dataset.shift;
  // NOTE: the detail queue's in-flight requests live at module scope, so a request a
  // test left pending would hold a slot in the next one. Imported here, not at the top:
  // a static import would load the store before a test file's `vi.mock` could replace
  // a module the store imports.
  const { resetDetailsInFlight } = await import('@/store');
  resetDetailsInFlight();
});
