import { SHIFT_LS_KEY, SHIFTS } from '@/constants';
import type { Shift } from '@/types';

import { sharedLog } from './logger';
import { readStoredValue, storeValue } from './storedValue';

const logger = sharedLog.getLogger('shiftStorage');

/** @description Narrows a stored value to a `Shift`. */
function isShift(value: unknown): value is Shift {
  return SHIFTS.some((candidate) => candidate === value);
}

/**
 * @description Reads the shift stored under `SHIFT_LS_KEY`.
 * @returns the stored shift, or `'auto'` when none is stored, the value is not a shift,
 * or `localStorage` throws (storage disabled)
 */
export function readStoredShift(): Shift {
  return readStoredValue({
    fallback: 'auto',
    isValue: isShift,
    key: SHIFT_LS_KEY,
    storage: 'localStorage',
  });
}

/**
 * @description Stores `shift` under `SHIFT_LS_KEY`, so the next visit starts on it.
 * @note A failed write (storage disabled or full) is logged, not thrown: the shift
 * still applies for this visit.
 */
export function storeShift(shift: Shift): void {
  storeValue({
    key: SHIFT_LS_KEY,
    logger,
    logLabel: '[storeShift] : Could not store the shift',
    storage: 'localStorage',
    value: shift,
  });
}

/**
 * @description Applies `shift` to the page as `<html data-shift>`, which `index.css`
 * reads to pick the color scheme. `auto` removes the attribute.
 */
export function applyShift(shift: Shift): void {
  if (shift === 'auto') {
    delete document.documentElement.dataset.shift;
    return;
  }
  document.documentElement.dataset.shift = shift;
}
