import { HANGAR_GATE_MESSAGES, HANGAR_NOTICE_SS_KEY } from '@/constants';
import type { HangarGateReason, Nullable } from '@/types';

import { sharedLog } from './logger';
import { clearStoredValue, readStoredValue, storeValue } from './storedValue';

const logger = sharedLog.getLogger('hangarNotice');

/** @description Narrows a stored value to a `HangarGateReason`. */
function isHangarGateReason(value: unknown): value is HangarGateReason {
  return typeof value === 'string' && Object.hasOwn(HANGAR_GATE_MESSAGES, value);
}

/**
 * @description Stores why the hangar was shut under `HANGAR_NOTICE_SS_KEY`, so the next
 * load can tell the visitor (`readHangarNotice`): the page that reloads into wiki mode,
 * or the redirect that removes a refused `?view=hangar`.
 * @note A failed write (storage disabled or full) is logged, not thrown: the next load
 * is still in wiki mode, only without the reason.
 */
export function storeHangarNotice(reason: HangarGateReason): void {
  storeValue({
    key: HANGAR_NOTICE_SS_KEY,
    logger,
    logLabel: '[storeHangarNotice] : Could not store the notice',
    storage: 'sessionStorage',
    value: reason,
  });
}

/**
 * @description Reads the reason `storeHangarNotice` stored. Pair it with
 * `clearHangarNotice`, so the notice shows once.
 * @returns the stored reason, or `null` when none is stored, the value is not a reason,
 * or `sessionStorage` throws (storage disabled)
 * @note The root loader reads it once per page load (`resolveLanding`), before anything
 * renders.
 */
export function readHangarNotice(): Nullable<HangarGateReason> {
  return readStoredValue({
    fallback: null,
    isValue: isHangarGateReason,
    key: HANGAR_NOTICE_SS_KEY,
    storage: 'sessionStorage',
  });
}

/**
 * @description Clears the reason `storeHangarNotice` stored, once it has been read.
 * @note A failed removal (storage disabled) is ignored: there was nothing to read.
 */
export function clearHangarNotice(): void {
  clearStoredValue({ key: HANGAR_NOTICE_SS_KEY, storage: 'sessionStorage' });
}
