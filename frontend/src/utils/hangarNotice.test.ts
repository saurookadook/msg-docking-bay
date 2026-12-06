import { describe, expect, it, vi } from 'vitest';

import { HANGAR_NOTICE_SS_KEY } from '@/constants';

import { clearHangarNotice, readHangarNotice, storeHangarNotice } from './hangarNotice';
import { sharedLog } from './logger';

describe('hangarNotice', () => {
  describe('storeHangarNotice', () => {
    it('stores the reason as JSON in sessionStorage', () => {
      storeHangarNotice('context-lost');

      expect(sessionStorage.getItem(HANGAR_NOTICE_SS_KEY)).toBe('"context-lost"');
    });

    it.each([
      ['an Error', new Error('Quota exceeded')],
      ['a non-Error value', 'storage disabled'],
    ])('logs %s that sessionStorage throws, without throwing', (_kind, thrown) => {
      const errorSpy = vi
        .spyOn(sharedLog.getLogger('hangarNotice'), 'error')
        .mockImplementation(() => {});
      vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
        throw thrown;
      });

      expect(() => storeHangarNotice('reduced-motion')).not.toThrow();
      expect(errorSpy).toHaveBeenCalledWith(
        '[storeHangarNotice] : Could not store the notice',
        'reduced-motion',
        expect.any(Error),
      );
    });
  });

  describe('readHangarNotice', () => {
    it('returns the stored reason without clearing it', () => {
      sessionStorage.setItem(HANGAR_NOTICE_SS_KEY, JSON.stringify('reduced-motion'));

      expect(readHangarNotice()).toBe('reduced-motion');
      expect(sessionStorage.getItem(HANGAR_NOTICE_SS_KEY)).toBe('"reduced-motion"');
    });

    it.each([
      ['nothing is stored', null],
      ['the value is not JSON', 'reduced-motion'],
      ['the value is not a reason', JSON.stringify('toString')],
    ])('returns null when %s', (_reason, storedValue) => {
      if (storedValue != null)
        sessionStorage.setItem(HANGAR_NOTICE_SS_KEY, storedValue);

      expect(readHangarNotice()).toBeNull();
    });

    it('returns null when sessionStorage throws', () => {
      vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
        throw new DOMException('Storage is disabled', 'SecurityError');
      });

      expect(readHangarNotice()).toBeNull();
    });
  });

  describe('clearHangarNotice', () => {
    it('clears the stored reason', () => {
      sessionStorage.setItem(HANGAR_NOTICE_SS_KEY, JSON.stringify('context-lost'));

      clearHangarNotice();

      expect(sessionStorage.getItem(HANGAR_NOTICE_SS_KEY)).toBeNull();
    });

    it('does not throw when sessionStorage throws', () => {
      vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => {
        throw new DOMException('Storage is disabled', 'SecurityError');
      });

      expect(() => clearHangarNotice()).not.toThrow();
    });
  });
});
