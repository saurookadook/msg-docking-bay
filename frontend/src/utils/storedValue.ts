import type { Logger } from 'loglevel';

import { safeParseJSON } from './safeParseJSON';

/** @description Which Web Storage area a value lives in. */
export type StorageArea = 'localStorage' | 'sessionStorage';

/**
 * @description Reads the JSON value stored under `key` in `storage`.
 * @returns the stored value when `isValue` accepts it, or `fallback` when nothing is
 * stored, the value is not JSON, `isValue` refuses it, or the storage throws (disabled)
 * @note `storage` is named, not passed, so that reaching the storage area itself, which
 * throws in some browsers when storage is blocked, happens inside the guard.
 */
export function readStoredValue<Value, Fallback>({
  fallback,
  isValue,
  key,
  storage,
}: {
  fallback: Fallback;
  isValue: (value: unknown) => value is Value;
  key: string;
  storage: StorageArea;
}): Value | Fallback {
  try {
    const storedValue = safeParseJSON(globalThis[storage].getItem(key) ?? '');
    return isValue(storedValue) ? storedValue : fallback;
  } catch {
    return fallback;
  }
}

/**
 * @description Stores `value` as JSON under `key` in `storage`.
 * @note A failed write (storage disabled or full) is logged on `logger` as
 * `logLabel`, with the value and the error, not thrown: callers treat storage as a
 * convenience for the next visit.
 */
export function storeValue({
  key,
  logger,
  logLabel,
  storage,
  value,
}: {
  key: string;
  logger: Logger;
  logLabel: string;
  storage: StorageArea;
  value: unknown;
}): void {
  try {
    globalThis[storage].setItem(key, JSON.stringify(value));
  } catch (error) {
    const err = error instanceof Error ? error : new Error(String(error));
    logger.error(logLabel, value, err);
  }
}

/**
 * @description Removes the value stored under `key` in `storage`.
 * @note A failed removal (storage disabled) is ignored: storage that throws holds no
 * value to remove.
 */
export function clearStoredValue({
  key,
  storage,
}: {
  key: string;
  storage: StorageArea;
}): void {
  try {
    globalThis[storage].removeItem(key);
  } catch {
    // NOTE: storage that throws holds no value to clear.
  }
}
