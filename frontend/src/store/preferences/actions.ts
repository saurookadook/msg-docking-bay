import { SET_MODE, SET_SHIFT } from '@/store/actionTypes';
import type { BaseAction } from '@/store/types';
import type { HangarGateReason, Mode, Shift } from '@/types';
import {
  applyShift,
  pageReload,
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
 * @description Loads the landing mode, which the root loader resolved and stored
 * (`resolveLanding`), into the store after mount (REACT-14).
 * @note It neither reads nor writes storage.
 */
export function hydrateMode({ dispatch, mode }: BaseAction & { mode: Mode }): void {
  return dispatch({ type: SET_MODE, payload: { preferences: { mode } } });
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
