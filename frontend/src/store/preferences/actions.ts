import { SET_MODE, SET_SHIFT } from '@/store/actionTypes';
import type { BaseAction } from '@/store/types';
import type { HangarGateReason, Mode, Shift } from '@/types';
import {
  applyShift,
  pageReload,
  readStoredMode,
  readStoredShift,
  storeHangarNotice,
  storeMode,
  storeShift,
} from '@/utils';

/** @description Switches the deck to `mode`: stores it, and records it. */
export function setMode({ dispatch, mode }: BaseAction & { mode: Mode }): void {
  storeMode(mode);
  return dispatch({ type: SET_MODE, payload: { preferences: { mode } } });
}

/**
 * @description Drops a visitor out of the hangar mid-visit, because its gate shut or the
 * scene lost its WebGL context: switches to wiki mode, stores `reason` for the reloaded
 * page to show (`readHangarNotice`), then reloads, which releases the scene's GPU memory.
 */
export function dropHangarMode({
  dispatch,
  reason,
}: BaseAction & { reason: HangarGateReason }): void {
  setMode({ dispatch, mode: 'wiki' });
  storeHangarNotice(reason);
  pageReload.reload();
}

/**
 * @description Loads the stored mode into the store after mount (REACT-14).
 * @note It does not write storage back.
 */
export function hydrateMode({ dispatch }: BaseAction): void {
  return dispatch({
    type: SET_MODE,
    payload: { preferences: { mode: readStoredMode() } },
  });
}

/** @description Switches the deck to `shift`: applies it, stores it, and records it. */
export function setShift({ dispatch, shift }: BaseAction & { shift: Shift }): void {
  applyShift(shift);
  storeShift(shift);
  return dispatch({ type: SET_SHIFT, payload: { preferences: { shift } } });
}

/**
 * @description Loads the stored shift into the store after mount (REACT-14).
 * @note It does not write storage back; it re-applies the shift only so the page and
 * the store agree even when `index.html`'s script didn't run.
 */
export function hydrateShift({ dispatch }: BaseAction): void {
  const storedShift = readStoredShift();
  applyShift(storedShift);
  return dispatch({
    type: SET_SHIFT,
    payload: { preferences: { shift: storedShift } },
  });
}
