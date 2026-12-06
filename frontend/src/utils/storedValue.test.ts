import { describe, expect, it, vi } from 'vitest';

import { sharedLog } from './logger';
import {
  clearStoredValue,
  readStoredValue,
  storeValue,
  type StorageArea,
} from './storedValue';

const mockKey = 'msgdb.test-value';
const logger = sharedLog.getLogger('storedValue__tests');

function isDeck(value: unknown): value is 'upper' | 'lower' {
  return value === 'upper' || value === 'lower';
}

function readDeck(storage: StorageArea) {
  return readStoredValue({ fallback: null, isValue: isDeck, key: mockKey, storage });
}

describe('storedValue', () => {
  describe('readStoredValue', () => {
    it.each<StorageArea>(['localStorage', 'sessionStorage'])(
      'reads the value stored in %s',
      (storage) => {
        globalThis[storage].setItem(mockKey, JSON.stringify('lower'));

        expect(readDeck(storage)).toBe('lower');
      },
    );

    it.each([
      ['nothing is stored', null],
      ['the value is not JSON', 'lower'],
      ['the guard refuses the value', JSON.stringify('middle')],
    ])('returns the fallback when %s', (_reason, storedValue) => {
      if (storedValue != null) localStorage.setItem(mockKey, storedValue);

      expect(readDeck('localStorage')).toBeNull();
    });

    it('returns the fallback when the storage throws', () => {
      vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
        throw new DOMException('Storage is disabled', 'SecurityError');
      });

      expect(readDeck('localStorage')).toBeNull();
    });

    it('returns the fallback when reaching the storage area throws', () => {
      vi.spyOn(globalThis, 'localStorage', 'get').mockImplementation(() => {
        throw new DOMException('Storage is blocked', 'SecurityError');
      });

      expect(readDeck('localStorage')).toBeNull();
    });
  });

  describe('storeValue', () => {
    it.each<StorageArea>(['localStorage', 'sessionStorage'])(
      'stores the value as JSON in %s',
      (storage) => {
        storeValue({
          key: mockKey,
          logger,
          logLabel: 'unused',
          storage,
          value: 'upper',
        });

        expect(globalThis[storage].getItem(mockKey)).toBe('"upper"');
      },
    );

    it.each([
      ['an Error', new Error('Quota exceeded')],
      ['a DOMException', new DOMException('Quota exceeded', 'QuotaExceededError')],
      ['a non-Error value', 'storage disabled'],
    ])(
      'logs %s that the storage throws as an Error, without throwing',
      (_kind, thrown) => {
        const errorSpy = vi.spyOn(logger, 'error').mockImplementation(() => {});
        vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
          throw thrown;
        });

        expect(() =>
          storeValue({
            key: mockKey,
            logger,
            logLabel: '[storeDeck] : Could not store the deck',
            storage: 'localStorage',
            value: 'upper',
          }),
        ).not.toThrow();
        expect(errorSpy).toHaveBeenCalledExactlyOnceWith(
          '[storeDeck] : Could not store the deck',
          'upper',
          expect.any(Error),
        );
      },
    );

    it('logs, without throwing, when reaching the storage area throws', () => {
      const errorSpy = vi.spyOn(logger, 'error').mockImplementation(() => {});
      vi.spyOn(globalThis, 'sessionStorage', 'get').mockImplementation(() => {
        throw new DOMException('Storage is blocked', 'SecurityError');
      });

      storeValue({
        key: mockKey,
        logger,
        logLabel: '[storeDeck] : Could not store the deck',
        storage: 'sessionStorage',
        value: 'lower',
      });

      expect(errorSpy).toHaveBeenCalledExactlyOnceWith(
        '[storeDeck] : Could not store the deck',
        'lower',
        expect.any(Error),
      );
    });
  });

  describe('clearStoredValue', () => {
    it.each<StorageArea>(['localStorage', 'sessionStorage'])(
      'removes the value stored in %s',
      (storage) => {
        globalThis[storage].setItem(mockKey, JSON.stringify('upper'));

        clearStoredValue({ key: mockKey, storage });

        expect(globalThis[storage].getItem(mockKey)).toBeNull();
      },
    );

    it('does not throw when the storage throws', () => {
      vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => {
        throw new DOMException('Storage is disabled', 'SecurityError');
      });

      expect(() =>
        clearStoredValue({ key: mockKey, storage: 'sessionStorage' }),
      ).not.toThrow();
    });
  });
});
