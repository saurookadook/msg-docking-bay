import { MODE_LS_KEY, MODES } from '@/constants';
import type { Mode } from '@/types';

import { sharedLog } from './logger';
import { readStoredValue, storeValue } from './storedValue';

const logger = sharedLog.getLogger('modeStorage');

/** @description Narrows a stored value, or a search param, to a `Mode`. */
export function isMode(value: unknown): value is Mode {
  return MODES.some((candidate) => candidate === value);
}

/**
 * @description Reads the mode stored under `MODE_LS_KEY`.
 * @returns the stored mode, or `'wiki'` when none is stored, the value is not a mode,
 * or `localStorage` throws (storage disabled)
 */
export function readStoredMode(): Mode {
  return readStoredValue({
    fallback: 'wiki',
    isValue: isMode,
    key: MODE_LS_KEY,
    storage: 'localStorage',
  });
}

/**
 * @description Stores `mode` under `MODE_LS_KEY`, so the next visit starts on it.
 * @note A failed write (storage disabled or full) is logged, not thrown: the mode
 * still applies for this visit.
 */
export function storeMode(mode: Mode): void {
  storeValue({
    key: MODE_LS_KEY,
    logger,
    logLabel: '[storeMode] : Could not store the mode',
    storage: 'localStorage',
    value: mode,
  });
}
