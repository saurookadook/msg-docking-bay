import { describe, expect, it, vi } from 'vitest';

import { stubMatchMedia, stubWebGL2 } from '@/utils/testing';

import {
  hangarGateShutReason,
  isReducedMotionPreferred,
  isWebGL2Supported,
  subscribeToReducedMotion,
} from './hangarGate';

describe('hangarGate', () => {
  describe('isWebGL2Supported', () => {
    it('is true when a canvas gives a webgl2 context, and releases it', () => {
      const { getContext, loseContext } = stubWebGL2(true);

      expect(isWebGL2Supported()).toBe(true);
      expect(getContext).toHaveBeenCalledWith('webgl2');
      expect(loseContext).toHaveBeenCalledOnce();
    });

    it('is true when the context has no WEBGL_lose_context extension', () => {
      vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
        getExtension: () => null,
      } as unknown as WebGL2RenderingContext);

      expect(isWebGL2Supported()).toBe(true);
    });

    it('is false when a canvas gives no webgl2 context', () => {
      stubWebGL2(false);

      expect(isWebGL2Supported()).toBe(false);
    });

    it('is false when creating the context throws', () => {
      vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation(() => {
        throw new Error('GPU process crashed');
      });

      expect(isWebGL2Supported()).toBe(false);
    });
  });

  describe('hangarGateShutReason', () => {
    it.each([
      [true, false, null],
      [true, true, 'reduced-motion'],
      [false, false, 'no-webgl2'],
      [false, true, 'no-webgl2'],
    ] as const)(
      'with WebGL2 %s and reduced motion %s, is %s',
      (hasWebGL2, isReducedMotion, reason) => {
        expect(hangarGateShutReason({ hasWebGL2, isReducedMotion })).toBe(reason);
      },
    );
  });

  describe('isReducedMotionPreferred', () => {
    it.each([true, false])('reads the media query when it matches is %s', (matches) => {
      stubMatchMedia(matches);

      expect(isReducedMotionPreferred()).toBe(matches);
      expect(window.matchMedia).toHaveBeenCalledWith(
        '(prefers-reduced-motion: reduce)',
      );
    });

    it('is false when the browser has no matchMedia', () => {
      expect(isReducedMotionPreferred()).toBe(false);
    });
  });

  describe('subscribeToReducedMotion', () => {
    it('calls back on each change until unsubscribed', () => {
      const mediaQueryList = stubMatchMedia(false);
      const onChange = vi.fn();

      const unsubscribe = subscribeToReducedMotion(onChange);
      mediaQueryList.setMatches(true);
      unsubscribe();
      mediaQueryList.setMatches(false);

      expect(onChange).toHaveBeenCalledOnce();
      expect(mediaQueryList.removeEventListener).toHaveBeenCalledWith(
        'change',
        onChange,
      );
    });

    it('returns a no-op when the browser has no matchMedia', () => {
      const unsubscribe = subscribeToReducedMotion(vi.fn());

      expect(() => unsubscribe()).not.toThrow();
    });
  });
});
