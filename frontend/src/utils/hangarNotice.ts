import { HANGAR_GATE_MESSAGES, HANGAR_NOTICE_SS_KEY } from '@/constants';
import type { HangarGateReason, Nullable } from '@/types';

import { sharedLog } from './logger';
import { safeParseJSON } from './safeParseJSON';

const logger = sharedLog.getLogger('hangarNotice');

/** @description Narrows a stored value to a `HangarGateReason`. */
function isHangarGateReason(value: unknown): value is HangarGateReason {
  return typeof value === 'string' && Object.hasOwn(HANGAR_GATE_MESSAGES, value);
}

/**
 * @description Stores why the hangar was shut under `HANGAR_NOTICE_SS_KEY`, so the page
 * that reloads into wiki mode can tell the visitor (`readHangarNotice`).
 * @note A failed write (storage disabled or full) is logged, not thrown: the page still
 * reloads into wiki mode, only without the reason.
 */
export function storeHangarNotice(reason: HangarGateReason): void {
  try {
    sessionStorage.setItem(HANGAR_NOTICE_SS_KEY, JSON.stringify(reason));
  } catch (error) {
    const err = error instanceof Error ? error : new Error(String(error));
    logger.error('[storeHangarNotice] : Could not store the notice', reason, err);
  }
}

/**
 * @description Reads the reason `storeHangarNotice` stored. Pair it with
 * `clearHangarNotice`, so the notice shows once.
 * @returns the stored reason, or `null` when none is stored, the value is not a reason,
 * or `sessionStorage` throws (storage disabled)
 * @note It only reads, so a render may call it (a `useState` initializer).
 */
export function readHangarNotice(): Nullable<HangarGateReason> {
  try {
    const storedReason = safeParseJSON(
      sessionStorage.getItem(HANGAR_NOTICE_SS_KEY) ?? '',
    );
    return isHangarGateReason(storedReason) ? storedReason : null;
  } catch {
    return null;
  }
}

/**
 * @description Clears the reason `storeHangarNotice` stored, once it has been read.
 * @note A failed removal (storage disabled) is ignored: there was nothing to read.
 */
export function clearHangarNotice(): void {
  try {
    sessionStorage.removeItem(HANGAR_NOTICE_SS_KEY);
  } catch {
    // NOTE: storage that throws holds no notice to clear.
  }
}
