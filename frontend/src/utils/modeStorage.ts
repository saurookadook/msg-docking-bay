import { MODE_LS_KEY, MODES } from '@/constants';
import type { Mode } from '@/types';
import { sharedLog } from './logger';
import { safeParseJSON } from './safeParseJSON';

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
  try {
    const storedMode = safeParseJSON(localStorage.getItem(MODE_LS_KEY) ?? '');
    return isMode(storedMode) ? storedMode : 'wiki';
  } catch {
    return 'wiki';
  }
}

/**
 * @description Stores `mode` under `MODE_LS_KEY`, so the next visit starts on it.
 * @note A failed write (storage disabled or full) is logged, not thrown: the mode
 * still applies for this visit.
 */
export function storeMode(mode: Mode): void {
  try {
    localStorage.setItem(MODE_LS_KEY, JSON.stringify(mode));
  } catch (error) {
    const err = error instanceof Error ? error : new Error(String(error));
    logger.error('[storeMode] : Could not store the mode', mode, err);
  }
}
