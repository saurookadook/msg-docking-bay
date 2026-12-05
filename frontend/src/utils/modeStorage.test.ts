import { describe, expect, it, vi } from 'vitest';

import { MODE_LS_KEY } from '@/constants';

import { sharedLog } from './logger';
import { readStoredMode, storeMode } from './modeStorage';

describe('modeStorage', () => {
  describe('readStoredMode', () => {
    it('reads the stored mode', () => {
      localStorage.setItem(MODE_LS_KEY, JSON.stringify('hangar'));

      expect(readStoredMode()).toBe('hangar');
    });

    it.each([
      ['nothing is stored', null],
      ['the value is not JSON', 'hangar'],
      ['the value is not a mode', JSON.stringify('cockpit')],
    ])('falls back to wiki when %s', (_reason, storedValue) => {
      if (storedValue != null) localStorage.setItem(MODE_LS_KEY, storedValue);

      expect(readStoredMode()).toBe('wiki');
    });

    it('falls back to wiki when localStorage throws', () => {
      vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
        throw new DOMException('Storage is disabled', 'SecurityError');
      });

      expect(readStoredMode()).toBe('wiki');
    });
  });

  describe('storeMode', () => {
    it('stores the mode as JSON', () => {
      storeMode('hangar');

      expect(localStorage.getItem(MODE_LS_KEY)).toBe('"hangar"');
    });

    it('does not throw when localStorage throws', () => {
      vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
        throw new DOMException('Quota exceeded', 'QuotaExceededError');
      });

      expect(() => storeMode('wiki')).not.toThrow();
    });

    it.each([
      ['an Error', new Error('Quota exceeded')],
      ['a DOMException', new DOMException('Quota exceeded', 'QuotaExceededError')],
      ['a non-Error value', 'storage disabled'],
    ])('logs %s that localStorage throws as an Error', (_kind, thrown) => {
      const errorSpy = vi
        .spyOn(sharedLog.getLogger('modeStorage'), 'error')
        .mockImplementation(() => {});
      vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
        throw thrown;
      });

      storeMode('hangar');

      expect(errorSpy).toHaveBeenCalledWith(
        '[storeMode] : Could not store the mode',
        'hangar',
        expect.any(Error),
      );
    });
  });
});
